"""
RAG 总流水线 — 文档解析 → 语义切片 → BM25+向量双索引 → 入库 → 上下文组装检索

v3.0 改进：
- 集成 Query 预处理（query_rewriter）
- 集成 BM25 索引构建
- Small-to-Big 上下文扩展
- chunk 去重与上下文排序
- RAG 评估日志
"""
from __future__ import annotations

import logging
import asyncio
from typing import Optional

from backend.rag.chunker import Chunker
from backend.rag.embedder import embed_texts
from backend.rag.vector_store import vector_store
from backend.rag.retriever import retriever
from backend.rag.query_rewriter import query_rewriter
from backend.rag.evaluator import rag_evaluator
from config.settings import MAX_CONTEXT_LENGTH, DEDUP_JACCARD_THRESHOLD

logger = logging.getLogger(__name__)


class RAGPipeline:
    """RAG 处理总流水线 (v3.0)"""

    def __init__(self):
        self.chunker = Chunker()
        self.vector_store = vector_store
        self.retriever = retriever
        self.query_rewriter = query_rewriter

    async def index_paper(
        self,
        paper_id: str,
        title: str,
        full_text: str,
        pages_text: list[str] | None = None,
    ) -> dict:
        """
        索引论文（分块 + 双索引入库）

        Args:
            paper_id: 论文唯一 ID
            title: 论文标题
            full_text: 全文文本
            pages_text: 分页文本列表

        Returns:
            {"success": bool, "chunk_count": int, "bm25_ready": bool, "error": str | None}
        """
        try:
            # 先删除旧数据
            self.vector_store.delete_by_paper(paper_id)
            self.retriever.remove_bm25_index(paper_id)

            # 切片（使用 Chunking 2.0 语义感知分块）
            if pages_text:
                all_chunks = []
                for page_num, page_text in enumerate(pages_text, 1):
                    chunks = self.chunker.chunk_text(
                        text=page_text,
                        paper_id=paper_id,
                        title=title,
                        page_number=page_num,
                    )
                    all_chunks.extend(chunks)
            else:
                all_chunks = self.chunker.chunk_text(
                    text=full_text,
                    paper_id=paper_id,
                    title=title,
                )

            if not all_chunks:
                return {"success": False, "chunk_count": 0, "bm25_ready": False, "error": "文本为空，无法切片"}

            # 批量向量化并入库
            texts = [c["content"] for c in all_chunks]
            embeddings = embed_texts(texts)

            ids = [c["id"] for c in all_chunks]
            metadatas = [c["metadata"] for c in all_chunks]

            self.vector_store.add_documents(
                ids=ids,
                documents=texts,
                embeddings=embeddings,
                metadatas=metadatas,
            )

            # BM25 索引（自动构建，若 rank_bm25 未安装则静默跳过）
            bm25_ready = False
            try:
                self.retriever.build_bm25_index(paper_id, all_chunks)
                bm25_ready = True
            except Exception as e:
                logger.info(f"BM25 索引跳过（可能未安装 rank_bm25）: {e}")

            logger.info(
                f"论文 {paper_id} 索引完成: {len(all_chunks)} chunks, "
                f"BM25={'已就绪' if bm25_ready else '未启用'}"
            )
            return {
                "success": True,
                "chunk_count": len(all_chunks),
                "bm25_ready": bm25_ready,
                "error": None,
            }

        except Exception as e:
            logger.error(f"论文索引失败 [{paper_id}]: {e}")
            return {"success": False, "chunk_count": 0, "bm25_ready": False, "error": str(e)}

    async def search(
        self,
        query: str,
        paper_id: str | None = None,
        top_k: int = 5,
        chat_history: Optional[list[dict]] = None,
    ) -> list[dict]:
        """
        增强检索：Query 改写 → 多路检索 → 上下文组装

        Args:
            query: 用户查询
            paper_id: 限定论文 ID
            top_k: 返回结果数
            chat_history: 对话历史（用于 Query 改写上下文注入）

        Returns:
            [{"id": str, "content": str, "metadata": dict, "score": float, ...}, ...]
        """
        try:
            # 步骤 1: Query 预处理（改写 + 多查询融合）
            rewrite_result = await self.query_rewriter.rewrite(
                query=query,
                chat_history=chat_history,
                paper_context=f"paper_id={paper_id}" if paper_id else None,
            )

            # 步骤 2: 多路检索（使用多查询融合）
            retrieval_queries = rewrite_result.get("queries", [query])
            results = await self.retriever.retrieve(
                query=query,
                top_k=top_k,
                paper_id=paper_id,
                queries=retrieval_queries if len(retrieval_queries) > 1 else None,
            )

            # 步骤 3: Small-to-Big 上下文扩展
            results = self._expand_context(results)

            # 步骤 4: 去重与排序
            results = self._deduplicate_chunks(results)
            results = self._sort_context(results)

            # 步骤 5: 截断控制
            results = self._truncate_context(results)

            # 步骤 6: 评估日志记录
            self._log_retrieval(query, results, rewrite_result)

            return results

        except Exception as e:
            logger.error(f"RAG 检索失败: {e}")
            # 降级：使用最简单的向量检索
            return await self.retriever.retrieve(query, top_k=top_k, paper_id=paper_id)

    # ==================== 上下文组装 ====================

    def _expand_context(self, chunks: list[dict]) -> list[dict]:
        """
        Small-to-Big 上下文扩展

        如果 chunk 的 metadata 包含 section_id，尝试获取同 section 的相邻 chunk。
        """
        if not chunks:
            return chunks

        expanded = []
        seen_ids = set()

        for chunk in chunks:
            chunk_id = chunk.get("id", "")
            if chunk_id in seen_ids:
                continue
            seen_ids.add(chunk_id)
            expanded.append(chunk)

            # 尝试扩展相邻 chunk
            section_id = chunk.get("metadata", {}).get("section_id")
            if section_id:
                # 尝试添加相邻 chunk（prev / next）
                for neighbor_key in ("prev_chunk_id", "next_chunk_id"):
                    neighbor_id = chunk.get("metadata", {}).get(neighbor_key)
                    if neighbor_id and neighbor_id not in seen_ids:
                        try:
                            # 从向量库获取相邻 chunk
                            neighbor_chunks = self._get_chunk_by_id(neighbor_id)
                            for nc in neighbor_chunks:
                                if nc.get("id") not in seen_ids:
                                    seen_ids.add(nc["id"])
                                    # 给相邻 chunk 打上较低分，避免喧宾夺主
                                    nc["score"] = nc.get("score", 0) * 0.5
                                    nc["is_neighbor"] = True
                                    expanded.append(nc)
                        except Exception:
                            pass

        return expanded

    def _deduplicate_chunks(self, chunks: list[dict]) -> list[dict]:
        """
        去重相邻 chunk（Jaccard 相似度 > 阈值则合并）

        使用 Jaccard 系数判断两个 chunk 的内容重叠程度。
        """
        if len(chunks) <= 1:
            return chunks

        deduped = []
        for i, chunk in enumerate(chunks):
            if i == 0:
                deduped.append(chunk)
                continue

            prev = deduped[-1]
            jaccard = self._jaccard_similarity(
                prev.get("content", ""),
                chunk.get("content", ""),
            )

            if jaccard > DEDUP_JACCARD_THRESHOLD:
                # 合并：保留更长的 chunk
                if len(chunk.get("content", "")) > len(prev.get("content", "")):
                    deduped[-1] = chunk
                deduped[-1]["merged_from_dedup"] = True
            else:
                deduped.append(chunk)

        return deduped

    def _sort_context(self, chunks: list[dict]) -> list[dict]:
        """
        上下文排序：按 score 降序排列（v3.1 修复：不再按 paper_id 分组）

        修复前：sort_key = (paper_id, is_neighbor, page, -score)
        问题：同论文 chunk 集中排列，截断时只有一篇论文的 chunk 被保留。
        修复：score 为主序，paper_id 仅作 tiebreaker，确保多论文 chunk 均匀分布。
        """
        def sort_key(chunk):
            score = chunk.get("score", 0)
            paper_id = chunk.get("metadata", {}).get("paper_id", "")
            is_neighbor = 1 if chunk.get("is_neighbor") else 0
            # 邻居 chunk 排在同分 chunk 后面
            return (-score, is_neighbor)

        return sorted(chunks, key=sort_key)

    def _truncate_context(self, chunks: list[dict], max_length: int = MAX_CONTEXT_LENGTH) -> list[dict]:
        """截断上下文，控制总长度"""
        total = 0
        result = []
        for chunk in chunks:
            chunk_len = len(chunk.get("content", ""))
            if total + chunk_len > max_length:
                # 最后一个 chunk 做部分截断
                remaining = max_length - total
                if remaining > 100:  # 至少保留 100 字符
                    chunk["content"] = chunk["content"][:remaining]
                    result.append(chunk)
                break
            total += chunk_len
            result.append(chunk)
        return result

    def _jaccard_similarity(self, text1: str, text2: str) -> float:
        """计算两个文本的 Jaccard 相似度（基于字符 n-gram）"""
        if not text1 or not text2:
            return 0.0

        def ngrams(text: str, n: int = 3) -> set:
            return {text[i:i + n] for i in range(len(text) - n + 1)}

        set1 = ngrams(text1[:500])  # 只取前 500 字符比较
        set2 = ngrams(text2[:500])

        if not set1 or not set2:
            return 0.0

        intersection = len(set1 & set2)
        union = len(set1 | set2)
        return intersection / union if union > 0 else 0.0

    def _get_chunk_by_id(self, chunk_id: str) -> list[dict]:
        """通过 ID 获取 chunk（从向量库）"""
        # ChromaDB 支持 get 通过 ids
        try:
            collection = self.vector_store.get_collection()
            result = collection.get(
                ids=[chunk_id],
                include=["documents", "metadatas"],
            )
            if result["ids"]:
                return [{
                    "id": result["ids"][0],
                    "content": result["documents"][0] if result["documents"] else "",
                    "metadata": result["metadatas"][0] if result["metadatas"] else {},
                    "score": 0.0,
                }]
        except Exception:
            pass
        return []

    # ==================== 评估日志 ====================

    def _log_retrieval(
        self,
        query: str,
        results: list[dict],
        rewrite_result: dict,
    ) -> None:
        """异步记录检索评估日志"""
        try:
            rag_evaluator.log_retrieval(
                query=query,
                retrieved_chunks=results,
                metadata={
                    "rewrite_used": rewrite_result.get("rewrite_used", False),
                    "guard_score": rewrite_result.get("guard_score", 1.0),
                    "chunk_count": len(results),
                },
            )
        except Exception as e:
            logger.debug(f"评估日志写入失败（非关键）: {e}")


# 全局单例
rag_pipeline = RAGPipeline()
