"""
多路检索器 — 向量检索 + BM25 关键词检索 → RRF 融合 → 重排序

v3.0 改进：
- 真正实现 BM25 关键词检索（使用 rank_bm25 库）
- RRF (Reciprocal Rank Fusion) 融合两路结果
- 与 Cross-Encoder 精排器集成
"""
from __future__ import annotations

import logging
from typing import Optional

import numpy as np

from backend.rag.embedder import embed_text
from backend.rag.vector_store import vector_store
from backend.rag.reranker import reranker
from config.settings import (
    RETRIEVAL_TOP_K, BM25_TOP_K, RRF_K, RERANK_TOP_K, FINAL_TOP_K,
    MMR_LAMBDA, MMR_CANDIDATE_POOL, PAPER_MAX_CHUNKS, DIVERSITY_ENABLED,
)

logger = logging.getLogger(__name__)


class Retriever:
    """多路检索 + RRF 融合 + 重排序"""

    def __init__(self):
        self.vector_store = vector_store
        self.reranker = reranker
        self._bm25_indexes: dict = {}       # paper_id -> BM25Okapi 实例
        self._bm25_corpora: dict = {}       # paper_id -> [tokenized documents]
        self._bm25_doc_map: dict = {}       # paper_id -> [{id, content, metadata}]

    async def retrieve(
        self,
        query: str,
        top_k: int = RETRIEVAL_TOP_K,
        paper_id: Optional[str] = None,
        queries: Optional[list[str]] = None,  # 多查询融合支持
    ) -> list[dict]:
        """
        多路检索 + 重排序

        Args:
            query: 查询文本
            top_k: 返回结果数
            paper_id: 限定论文 ID
            queries: 多个改写查询（多查询融合），为 None 则仅用单 query

        Returns:
            [{"id": str, "content": str, "metadata": dict, "score": float, "source": str}, ...]
        """
        # 多查询向量检索
        search_queries = queries if queries else [query]
        all_vector_results = []

        for q in search_queries:
            try:
                q_embedding = embed_text(q)
                results = self.vector_store.search(
                    query_embedding=q_embedding,
                    top_k=BM25_TOP_K,
                    paper_id=paper_id,
                )
                for item in results:
                    all_vector_results.append({
                        "id": item["id"],
                        "content": item["content"],
                        "metadata": item["metadata"],
                        "score": 1.0 - item["distance"],
                        "source": "vector",
                    })
            except Exception as e:
                logger.warning(f"向量检索失败 (query='{q[:50]}'): {e}")

        # 向量检索结果按分数去重（保留最高分）
        vector_results = self._dedup_by_id(all_vector_results)

        # BM25 检索
        bm25_results = []
        try:
            bm25_results = self._bm25_search(query, paper_id=paper_id)
        except Exception as e:
            logger.debug(f"BM25 检索失败: {e}")

        # RRF 融合
        fused = self._reciprocal_rank_fusion(vector_results, bm25_results, k=RRF_K)

        # Cross-Encoder 精排
        reranked = self.reranker.rerank(query, fused, top_k=RERANK_TOP_K)

        # 论文多样性控制 (方案 A: MMR 去偏 + 方案 B: 论文封顶)
        if DIVERSITY_ENABLED:
            reranked = self._mmr_diversify(query, reranked)
            reranked = self._apply_paper_cap(reranked)

        # 返回最终 Top-K
        return reranked[:min(top_k, FINAL_TOP_K)]

    async def retrieve_by_keyword(
        self,
        query: str,
        paper_id: Optional[str] = None,
    ) -> list[dict]:
        """关键词精确匹配检索（增强版：优先 BM25，降级向量）"""
        # 先尝试 BM25
        try:
            bm25_results = self._bm25_search(query, paper_id=paper_id, top_k=10)
            if bm25_results:
                return bm25_results
        except Exception:
            pass

        # 降级到向量检索
        query_embedding = embed_text(query)
        vector_results = self.vector_store.search(
            query_embedding=query_embedding,
            top_k=10,
            paper_id=paper_id,
        )

        results = []
        for item in vector_results:
            results.append({
                "id": item["id"],
                "content": item["content"],
                "metadata": item["metadata"],
                "score": 1.0 - item["distance"],
                "source": "keyword",
            })
        return results

    # ==================== BM25 索引管理 ====================

    def build_bm25_index(self, paper_id: str, chunks: list[dict]) -> None:
        """
        为指定论文构建 BM25 索引

        Args:
            paper_id: 论文 ID
            chunks: 切片列表 [{"id": str, "content": str, "metadata": dict}, ...]
        """
        try:
            from rank_bm25 import BM25Okapi

            # 对中文文本进行分词（简单字符级分词 + 常用 n-gram）
            tokenized = [self._tokenize(c["content"]) for c in chunks]

            self._bm25_indexes[paper_id] = BM25Okapi(tokenized)
            self._bm25_corpora[paper_id] = tokenized
            self._bm25_doc_map[paper_id] = chunks
            logger.info(f"BM25 索引构建完成: {paper_id}, {len(chunks)} 文档")
        except ImportError:
            logger.warning("rank_bm25 未安装，BM25 检索不可用。安装: pip install rank-bm25")
        except Exception as e:
            logger.warning(f"BM25 索引构建失败 [{paper_id}]: {e}")

    def remove_bm25_index(self, paper_id: str) -> None:
        """删除指定论文的 BM25 索引"""
        self._bm25_indexes.pop(paper_id, None)
        self._bm25_corpora.pop(paper_id, None)
        self._bm25_doc_map.pop(paper_id, None)

    def _tokenize(self, text: str) -> list[str]:
        """
        中文分词（简单字符级 bigram + unigram）

        在没有 jieba 等分词库时，使用字符级 n-gram 作为 BM25 的分词策略。
        """
        text = text.strip()
        if not text:
            return []

        tokens = []

        # 字符级 unigram
        for ch in text:
            if ch.strip():
                tokens.append(ch)

        # 字符级 bigram（捕获短语信息）
        for i in range(len(text) - 1):
            bigram = text[i:i + 2]
            if bigram.strip() and len(bigram.strip()) == 2:
                tokens.append(bigram)

        # 按空格/标点分割的词（英文词）
        import re
        words = re.findall(r'[a-zA-Z]+', text)
        tokens.extend(words)

        return tokens

    def _bm25_search(
        self,
        query: str,
        paper_id: Optional[str] = None,
        top_k: int = BM25_TOP_K,
    ) -> list[dict]:
        """BM25 关键词检索"""
        if paper_id and paper_id in self._bm25_indexes:
            indexes = {paper_id: self._bm25_indexes[paper_id]}
            corpora = {paper_id: self._bm25_corpora.get(paper_id, [])}
            docs = {paper_id: self._bm25_doc_map.get(paper_id, [])}
        else:
            indexes = self._bm25_indexes
            corpora = self._bm25_corpora
            docs = self._bm25_doc_map

        if not indexes:
            return []

        tokenized_query = self._tokenize(query)
        results = []

        for pid, bm25 in indexes.items():
            try:
                scores = bm25.get_scores(tokenized_query)
                top_indices = np.argsort(scores)[::-1][:top_k]

                for idx in top_indices:
                    if scores[idx] > 0 and idx < len(docs.get(pid, [])):
                        doc = docs[pid][idx]
                        results.append({
                            "id": doc.get("id", ""),
                            "content": doc.get("content", ""),
                            "metadata": doc.get("metadata", {}),
                            "score": float(scores[idx]),
                            "source": "bm25",
                        })
            except Exception as e:
                logger.debug(f"BM25 检索失败 [{pid}]: {e}")
                continue

        # 全局去重、按分数排序
        results = self._dedup_by_id(results)
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    # ==================== RRF 融合 ====================

    def _reciprocal_rank_fusion(
        self,
        vector_results: list[dict],
        bm25_results: list[dict],
        k: int = 60,
    ) -> list[dict]:
        """
        Reciprocal Rank Fusion 融合多路检索结果

        RRF score = Σ 1/(k + rank_i)
        k=60 是常用平滑参数
        """
        if not bm25_results:
            return vector_results
        if not vector_results:
            return bm25_results

        # 为每条结果计算 RRF 分数
        rrf_scores: dict[str, float] = {}
        result_map: dict[str, dict] = {}

        # 向量检索路
        for rank, item in enumerate(vector_results):
            rrf_scores[item["id"]] = 1.0 / (k + rank + 1)
            result_map[item["id"]] = item

        # BM25 路
        for rank, item in enumerate(bm25_results):
            score = 1.0 / (k + rank + 1)
            if item["id"] in rrf_scores:
                rrf_scores[item["id"]] += score  # 累加
                # 保留两路中 source 更多样的结果
                if "source" in result_map[item["id"]] and "bm25" not in result_map[item["id"]]["source"]:
                    result_map[item["id"]]["source"] += "+bm25"
            else:
                rrf_scores[item["id"]] = score
                result_map[item["id"]] = item

        # 按 RRF 分数排序
        sorted_ids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)
        fused = []
        for doc_id in sorted_ids:
            item = result_map[doc_id]
            item["rrf_score"] = rrf_scores[doc_id]
            fused.append(item)

        return fused

    # ==================== 去重 ====================

    def _dedup_by_id(self, results: list[dict]) -> list[dict]:
        """按 ID 去重，保留最高分"""
        seen: dict[str, dict] = {}
        for item in results:
            item_id = item.get("id", "")
            if item_id not in seen or item.get("score", 0) > seen[item_id].get("score", 0):
                seen[item_id] = item
        return list(seen.values())

    # ==================== 论文多样性控制 ====================

    def _mmr_diversify(
        self,
        query: str,
        results: list[dict],
        lambda_param: float = MMR_LAMBDA,
        candidate_pool: int = MMR_CANDIDATE_POOL,
    ) -> list[dict]:
        """
        MMR (Maximal Marginal Relevance) 去偏：平衡相关度与论文多样性

        原理：
            MMR = λ × relevance_score - (1-λ) × max(sim with already selected)
            其中 "sim" 基于 paper_id 判断：同论文=1.0，不同论文=0.0

        步骤：
            1. 取候选池 (candidate_pool 个最高分结果)
            2. 贪心选择：每次选 MMR 分值最高的，加入已选集
            3. 已选集的 chunk 会对同论文的其他候选施加惩罚

        Args:
            query: 查询文本
            results: 已排序的检索结果
            lambda_param: 相关度权重 (0~1, 越大越侧重相关度)
            candidate_pool: 候选池大小

        Returns:
            多样性重排后的结果列表
        """
        if len(results) <= 1:
            return results

        # 归一化分数到 [0, 1]
        scores = [r.get("score", 0) for r in results]
        min_s, max_s = min(scores), max(scores)
        if max_s > min_s:
            normalized = [(s - min_s) / (max_s - min_s) for s in scores]
        else:
            normalized = [0.5] * len(scores)

        # 候选池：取前 candidate_pool 个
        candidates = results[:candidate_pool]
        norm_scores = normalized[:candidate_pool]

        selected: list[int] = []           # 已选索引
        selected_papers: set[str] = set()  # 已选论文集合
        remaining = list(range(len(candidates)))

        # MMR 贪心选择
        while remaining and len(selected) < len(candidates):
            best_idx = -1
            best_mmr = -float("inf")

            for idx in remaining:
                rel = lambda_param * norm_scores[idx]

                # 多样性惩罚：与已选论文相同的距离 = 1.0
                div_penalty = 0.0
                paper_id = candidates[idx].get("metadata", {}).get("paper_id", "")

                if paper_id and paper_id in selected_papers:
                    # 与已选论文相同 → 最大惩罚 (1-λ) × 1.0
                    div_penalty = 1.0
                elif selected:
                    # 未重复论文但已有入选 → 轻微偏好这类
                    div_penalty = 0.0

                mmr = rel - (1.0 - lambda_param) * div_penalty

                if mmr > best_mmr:
                    best_mmr = mmr
                    best_idx = idx

            if best_idx >= 0:
                selected.append(best_idx)
                remaining.remove(best_idx)
                paper_id = candidates[best_idx].get("metadata", {}).get("paper_id", "")
                if paper_id:
                    selected_papers.add(paper_id)

        # 按 MMR 重排并追加超出候选池的部分
        diversified = [candidates[i] for i in selected]
        # 将候选池之外的结果追加到末尾（保证完整性）
        for idx, item in enumerate(results):
            if idx >= candidate_pool:
                diversified.append(item)

        logger.debug(
            f"MMR 去偏: {len(results)} → {len(diversified)} (涉及 {len(selected_papers)} 篇论文, "
            f"λ={lambda_param})"
        )
        return diversified

    def _apply_paper_cap(
        self,
        results: list[dict],
        max_per_paper: int = PAPER_MAX_CHUNKS,
    ) -> list[dict]:
        """
        论文封顶：每篇论文在结果中最多保留 max_per_paper 个 chunk

        超出上限的 chunk 被后移（而不是删除），确保被挤出的论文也能进入 Top-K 前的候选。

        Args:
            results: 已排序的检索结果
            max_per_paper: 每篇论文最多保留 chunk 数

        Returns:
            封顶后的结果列表
        """
        if len(results) <= 1:
            return results

        capped = []
        overflow = []
        paper_counts: dict[str, int] = {}

        for item in results:
            paper_id = item.get("metadata", {}).get("paper_id", "")
            if not paper_id:
                capped.append(item)
                continue

            count = paper_counts.get(paper_id, 0)
            if count < max_per_paper:
                capped.append(item)
                paper_counts[paper_id] = count + 1
            else:
                overflow.append(item)

        # 将溢出的追加到末尾（不丢弃数据）
        capped.extend(overflow)

        if overflow:
            capped_papers = len(paper_counts)
            logger.debug(
                f"论文封顶: {len(results)} chunks → 前排 {len(capped)-len(overflow)} + 后置 {len(overflow)}, "
                f"涉及 {capped_papers} 篇论文, 上限 {max_per_paper}/篇"
            )

        return capped


# 全局单例
retriever = Retriever()
