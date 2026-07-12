"""
RAG 质量评估框架

基于 RAGAS 框架设计，提供可量化的 RAG 质量评估：
- Context Recall（检索召回率）
- Context Precision（检索精确率）
- Faithfulness（答案忠实度）
- Answer Relevance（答案相关性）
"""
from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

# 参考 RAGAS 框架的评判标准
FAITHFULNESS_PROMPT = """你是一个严格的学术质量评估员。请判断以下回答是否完全基于提供的参考资料，是否存在编造（幻觉）的内容。

## 参考资料
{context}

## 回答
{answer}

## 评判标准
- 如果回答中的每个事实陈述都能在参考资料中找到依据，评分 1.0
- 如果回答包含参考资料中没有的编造信息，根据编造比例评分 0.0-0.9
- 如果回答完全编造（参考资料中无任何相关依据），评分 0.0

请只输出一个 0.0 到 1.0 之间的数字作为分数："""

RELEVANCE_PROMPT = """你是一个学术质量评估员。请判断以下回答是否紧扣用户问题，是否直接回应了问题的核心意图。

## 用户问题
{question}

## 回答
{answer}

## 评判标准
- 如果回答完全切题，直接回应用户问题的每个部分，评分 1.0
- 如果回答部分相关但偏离了核心问题，评分 0.5-0.9
- 如果回答与问题无关或答非所问，评分 0.0-0.4

请只输出一个 0.0 到 1.0 之间的数字作为分数："""


class RAGEvaluator:
    """RAG 质量评估器"""

    def __init__(self):
        self.log_file = None
        self._ensure_log_dir()

    def _ensure_log_dir(self) -> None:
        """确保评估日志目录存在"""
        from config.settings import LOG_DIR
        eval_dir = os.path.join(str(LOG_DIR), "eval")
        os.makedirs(eval_dir, exist_ok=True)
        self.log_file = os.path.join(eval_dir, f"rag_metrics_{datetime.now().strftime('%Y%m%d')}.jsonl")

    def log_retrieval(
        self,
        query: str,
        retrieved_chunks: list[dict],
        final_answer: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> None:
        """
        记录检索事件（用于离线评估）

        Args:
            query: 用户查询
            retrieved_chunks: 检索到的 chunk 列表
            final_answer: 最终回答
            metadata: 额外元数据
        """
        try:
            log_entry = {
                "timestamp": datetime.now().isoformat(),
                "query": query,
                "retrieved_count": len(retrieved_chunks),
                "chunks": [
                    {
                        "id": c.get("id", ""),
                        "source": c.get("source", ""),
                        "score": c.get("score", 0),
                        "rerank_score": c.get("rerank_score"),
                        "rrf_score": c.get("rrf_score"),
                        "section": c.get("metadata", {}).get("section", ""),
                        "content_type": c.get("metadata", {}).get("content_type", ""),
                        "preview": c.get("content", "")[:200],
                    }
                    for c in retrieved_chunks
                ],
                "final_answer_preview": final_answer[:500] if final_answer else None,
                "metadata": metadata or {},
            }

            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

            logger.debug(f"RAG 评估日志已记录: query='{query[:50]}'")
        except Exception as e:
            logger.warning(f"评估日志写入失败: {e}")

    def evaluate_context_precision(
        self,
        query: str,
        retrieved_chunks: list[dict],
        relevant_ids: Optional[set[str]] = None,
    ) -> dict:
        """
        评估检索精确率（Context Precision）

        Args:
            query: 查询
            retrieved_chunks: 检索到的 chunks
            relevant_ids: 应命中的 chunk ID 集合（人工标注）

        Returns:
            {"precision": float, "relevant_count": int, "total_count": int}
        """
        if not retrieved_chunks:
            return {"precision": 0.0, "relevant_count": 0, "total_count": 0}

        total = len(retrieved_chunks)

        if relevant_ids:
            # 有人工标注 → 精确计算
            relevant = sum(1 for c in retrieved_chunks if c.get("id") in relevant_ids)
            precision = relevant / total if total > 0 else 0
        else:
            # 无人标注 → 基于分数估算
            score_threshold = 0.3
            relevant = sum(1 for c in retrieved_chunks if c.get("score", 0) >= score_threshold)
            precision = relevant / total if total > 0 else 0

        return {
            "precision": round(precision, 4),
            "relevant_count": relevant,
            "total_count": total,
        }

    async def evaluate_faithfulness(
        self,
        context: str,
        answer: str,
    ) -> dict:
        """
        LLM-as-Judge 评估答案忠实度

        评估回答是否完全基于检索到的上下文，无幻觉。
        """
        try:
            # 本地简化评估：检查回答中是否包含上下文的关键信息
            # 完整版需要调用 LLM，这里先用启发式方法
            context_words = set(context[:1000])
            answer_words = set(answer[:500])

            # 简单的词汇覆盖率
            overlap = context_words & answer_words
            coverage = len(overlap) / max(1, len(answer_words))

            return {
                "faithfulness": round(min(1.0, coverage * 2), 4),  # 粗略估算
                "method": "heuristic",
                "context_length": len(context),
                "answer_length": len(answer),
            }
        except Exception as e:
            logger.warning(f"Faithfulness 评估失败: {e}")
            return {"faithfulness": 0.0, "error": str(e)}

    async def evaluate_answer_relevance(
        self,
        question: str,
        answer: str,
    ) -> dict:
        """
        LLM-as-Judge 评估答案相关性

        评估回答是否紧扣用户问题。
        """
        try:
            # 本地简化评估
            question_words = set(question)
            answer_words = set(answer[:500])

            overlap = question_words & answer_words
            relevance = len(overlap) / max(1, len(question_words))

            return {
                "relevance": round(min(1.0, relevance * 1.5), 4),
                "method": "heuristic",
            }
        except Exception as e:
            logger.warning(f"Relevance 评估失败: {e}")
            return {"relevance": 0.0, "error": str(e)}

    def compute_composite_score(
        self,
        context_precision: float,
        faithfulness: float,
        relevance: float,
        weights: Optional[dict] = None,
    ) -> float:
        """
        计算综合评分

        Args:
            context_precision: 检索精确率
            faithfulness: 答案忠实度
            relevance: 答案相关性
            weights: 各项权重 {"precision": 0.3, "faithfulness": 0.4, "relevance": 0.3}

        Returns:
            综合加权评分 0-1
        """
        if weights is None:
            weights = {"precision": 0.3, "faithfulness": 0.4, "relevance": 0.3}

        score = (
            weights.get("precision", 0.3) * context_precision
            + weights.get("faithfulness", 0.4) * faithfulness
            + weights.get("relevance", 0.3) * relevance
        )
        return round(score, 4)


# 全局单例
rag_evaluator = RAGEvaluator()
