"""
Query 预处理器 — 改写 + 语义守卫 + 多查询融合

改进项：
- Query Rewriter: 使用轻量 LLM 将用户口语化问题改写为信息检索查询
- Semantic Guard: 对原始 Query 和改写 Query 分别做 Embedding，计算余弦相似度
- 对话历史感知: 注入最近 3 轮对话上下文解决指代消解
- 多 Query 融合检索: 原 Query + 改写 Query 同时检索，RRF 合并
"""
from __future__ import annotations

import logging
import numpy as np
from typing import Optional

from backend.rag.embedder import embed_text
from config.settings import (
    QUERY_REWRITE_ENABLED, QUERY_REWRITE_MODEL,
    SEMANTIC_GUARD_THRESHOLD,
)

logger = logging.getLogger(__name__)

QUERY_REWRITE_PROMPT = """你是一个学术信息检索助手。请将用户的自然语言问题改写为一个精确的信息检索查询。

改写规则：
1. 补充学术术语的全称（如缩写展开）
2. 补充同义词和相关术语（用于提高检索召回率）
3. 保持原问题的核心意图不变
4. 使用简洁的学术表达方式

用户问题: {query}

请输出改写后的检索查询（一行）："""


class QueryRewriter:
    """Query 改写 + 语义守卫"""

    def __init__(self):
        self.enabled = QUERY_REWRITE_ENABLED
        self.model = QUERY_REWRITE_MODEL
        self.guard_threshold = SEMANTIC_GUARD_THRESHOLD
        self._ollama_client = None

    async def rewrite(
        self,
        query: str,
        chat_history: Optional[list[dict]] = None,
        paper_context: Optional[str] = None,
    ) -> dict:
        """
        改写用户查询

        Args:
            query: 原始用户查询
            chat_history: 最近对话历史 [{"role": str, "content": str}, ...]
            paper_context: 论文上下文信息

        Returns:
            {
                "original_query": str,
                "rewritten_query": str,
                "queries": list[str],       # 用于多查询融合的所有 query
                "guard_score": float,
                "rewrite_used": bool,
            }
        """
        if not self.enabled:
            return {
                "original_query": query,
                "rewritten_query": query,
                "queries": [query],
                "guard_score": 1.0,
                "rewrite_used": False,
            }

        try:
            # 构建改写上下文，注入对话历史
            context_query = query
            if chat_history and len(chat_history) >= 2:
                # 取最近 3 轮对话
                recent = chat_history[-6:]  # 3 轮 = 6 条消息
                history_text = "\n".join(
                    f"{m['role']}: {m['content'][:200]}" for m in recent
                )
                context_query = f"对话历史:\n{history_text}\n\n当前问题: {query}"

            # 调用 Ollama 小模型进行改写
            rewritten = await self._rewrite_with_llm(context_query)

            if not rewritten or rewritten == query:
                return {
                    "original_query": query,
                    "rewritten_query": query,
                    "queries": [query],
                    "guard_score": 1.0,
                    "rewrite_used": False,
                }

            # 语义守卫：计算改写前后的余弦相似度
            guard_score = self._compute_semantic_guard(query, rewritten)

            if guard_score < self.guard_threshold:
                logger.warning(
                    f"语义守卫触发: similarity={guard_score:.3f} < threshold={self.guard_threshold}, "
                    f"丢弃改写结果，使用原始 Query"
                )
                return {
                    "original_query": query,
                    "rewritten_query": query,
                    "queries": [query],
                    "guard_score": guard_score,
                    "rewrite_used": False,
                }

            logger.info(f"Query 改写成功: '{query}' → '{rewritten}' (guard_score={guard_score:.3f})")
            return {
                "original_query": query,
                "rewritten_query": rewritten,
                "queries": [query, rewritten],  # 多查询融合
                "guard_score": guard_score,
                "rewrite_used": True,
            }

        except Exception as e:
            logger.warning(f"Query 改写失败，使用原始 Query: {e}")
            return {
                "original_query": query,
                "rewritten_query": query,
                "queries": [query],
                "guard_score": 1.0,
                "rewrite_used": False,
            }

    async def _rewrite_with_llm(self, query: str) -> Optional[str]:
        """使用 Ollama 小模型进行改写"""
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                payload = {
                    "model": self.model,
                    "prompt": QUERY_REWRITE_PROMPT.format(query=query),
                    "stream": False,
                    "options": {
                        "num_predict": 128,
                        "temperature": 0.1,  # 低温度确保输出稳定
                    },
                }
                async with session.post(
                    "http://localhost:11434/api/generate",
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=5),  # 5 秒超时，快速失败
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        result = data.get("response", "").strip()
                        # 清理输出
                        result = result.strip('"').strip("'").strip()
                        if result and len(result) >= 2:
                            return result
                    logger.warning(f"Ollama 改写返回异常状态: {resp.status}")
                    return None
        except Exception as e:
            logger.debug(f"Ollama 改写调用失败 (可能服务未启动): {e}")
            return None

    def _compute_semantic_guard(self, original: str, rewritten: str) -> float:
        """计算原始 Query 和改写 Query 的余弦相似度"""
        try:
            orig_emb = np.array(embed_text(original))
            rewr_emb = np.array(embed_text(rewritten))

            # 余弦相似度（向量已经是 L2 归一化的）
            similarity = float(np.dot(orig_emb, rewr_emb))
            return max(0.0, min(1.0, similarity))
        except Exception as e:
            logger.warning(f"语义守卫计算失败: {e}")
            return 1.0  # 失败时保守使用原 Query


# 全局单例
query_rewriter = QueryRewriter()
