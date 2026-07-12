"""
Layer 3: 语义记忆 (Semantic Memory)

存储：ChromaDB（复用现有向量库，新建 collection）
内容：历史对话的 LLM 摘要 + 用户洞察（向量化存储）
     每条摘要带时间戳 + 重要性评分
生命周期：按重要性 + 时效衰减
查询方式：语义相似度检索（Top-K）
"""
from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime
from typing import Optional

import numpy as np

from backend.rag.embedder import embed_text
from backend.rag.vector_store import vector_store
from config.settings import (
    MEMORY_DECAY_LAMBDA, ENABLE_MEMORY_LOCK, CHROMA_PERSIST_DIR,
)

logger = logging.getLogger(__name__)

SEMANTIC_MEMORY_COLLECTION = "semantic_memories"


class SemanticMemory:
    """
    语义记忆管理器

    向量化存储对话摘要和用户洞察，支持语义相似度检索。
    """

    def __init__(self):
        self._lock = threading.Lock() if ENABLE_MEMORY_LOCK else None
        self._chroma_client = None
        self._collection = None
        self._init_collection()

    def _with_lock(self, func, *args, **kwargs):
        if self._lock:
            with self._lock:
                return func(*args, **kwargs)
        return func(*args, **kwargs)

    def _init_collection(self) -> None:
        """初始化 ChromaDB collection"""
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings

            os.makedirs(CHROMA_PERSIST_DIR, exist_ok=True)
            self._chroma_client = chromadb.PersistentClient(
                path=CHROMA_PERSIST_DIR,
                settings=ChromaSettings(anonymized_telemetry=False),
            )

            # 尝试获取已有 collection
            try:
                self._collection = self._chroma_client.get_collection(SEMANTIC_MEMORY_COLLECTION)
                logger.info(f"语义记忆集合已存在: count={self._collection.count()}")
            except Exception:
                self._collection = self._chroma_client.create_collection(
                    name=SEMANTIC_MEMORY_COLLECTION,
                    metadata={"hnsw:space": "cosine"},
                )
                logger.info("语义记忆集合已创建")
        except Exception as e:
            logger.warning(f"语义记忆初始化失败: {e}")

    def add_summary(
        self,
        user_id: str,
        session_id: str,
        summary: str,
        importance: float = 0.5,
        metadata: Optional[dict] = None,
    ) -> Optional[str]:
        """
        添加对话摘要到语义记忆

        Args:
            user_id: 用户 ID
            session_id: 会话 ID
            summary: 摘要文本
            importance: 重要性评分 0-1
            metadata: 额外元数据

        Returns:
            记忆 ID
        """
        if not summary or not summary.strip():
            return None

        def _add():
            try:
                mem_id = f"sem_{user_id}_{session_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
                embedding = embed_text(summary)

                meta = {
                    "user_id": user_id,
                    "session_id": session_id,
                    "importance": importance,
                    "created_at": datetime.now().isoformat(),
                    "decay_rate": MEMORY_DECAY_LAMBDA,
                }
                if metadata:
                    meta.update(metadata)

                self._collection.add(
                    ids=[mem_id],
                    documents=[summary],
                    embeddings=[embedding],
                    metadatas=[meta],
                )
                logger.info(f"语义记忆已添加: {mem_id} (importance={importance})")
                return mem_id
            except Exception as e:
                logger.warning(f"语义记忆写入失败: {e}")
                return None

        return self._with_lock(_add)

    def search_memories(
        self,
        query: str,
        user_id: Optional[str] = None,
        top_k: int = 3,
        min_importance: float = 0.1,
    ) -> list[dict]:
        """
        语义搜索记忆

        Args:
            query: 查询文本
            user_id: 限定用户
            top_k: 返回条数
            min_importance: 最低重要性阈值（过滤衰减后的低价值记忆）

        Returns:
            [{"id": str, "summary": str, "score": float, "metadata": dict}, ...]
        """
        if not query or not self._collection:
            return []

        def _search():
            try:
                query_embedding = embed_text(query)

                where_filter = None
                if user_id:
                    where_filter = {"user_id": user_id}

                results = self._collection.query(
                    query_embeddings=[query_embedding],
                    n_results=top_k * 2,  # 多取一些，后续过滤
                    where=where_filter,
                    include=["documents", "metadatas", "distances"],
                )

                memories = []
                if results["ids"] and results["ids"][0]:
                    now = datetime.now()
                    for i, mem_id in enumerate(results["ids"][0]):
                        meta = results["metadatas"][0][i] if results["metadatas"] else {}
                        distance = results["distances"][0][i] if results["distances"] else 0

                        # 时效衰减计算
                        created_str = meta.get("created_at", "")
                        importance = meta.get("importance", 0.5)
                        decayed_score = self._compute_decay(importance, created_str, now)

                        if decayed_score >= min_importance:
                            memories.append({
                                "id": mem_id,
                                "summary": results["documents"][0][i] if results["documents"] else "",
                                "score": 1.0 - distance,
                                "decayed_score": decayed_score,
                                "metadata": meta,
                            })

                # 按综合得分排序（语义相似度 × 衰减重要性）
                memories.sort(key=lambda x: x["score"] * x["decayed_score"], reverse=True)
                return memories[:top_k]
            except Exception as e:
                logger.warning(f"语义记忆搜索失败: {e}")
                return []

        return self._with_lock(_search)

    def _compute_decay(
        self,
        importance: float,
        created_at: str,
        now: datetime,
    ) -> float:
        """计算时效衰减后的重要性分数

        衰减公式: score = importance * exp(-λ * days_since_creation)
        """
        try:
            created = datetime.fromisoformat(created_at)
        except (ValueError, TypeError):
            return importance

        days_since = (now - created).total_seconds() / 86400
        decayed = importance * np.exp(-MEMORY_DECAY_LAMBDA * days_since)
        return max(0.01, float(decayed))  # 不低于 0.01

    def decay_scores(self) -> int:
        """
        执行全局衰减 — 删除重要性过低的记忆

        Returns:
            删除的记忆条数
        """
        if not self._collection:
            return 0

        def _decay():
            try:
                count = self._collection.count()
                if count == 0:
                    return 0

                # 获取所有记忆
                results = self._collection.get(include=["metadatas"])
                if not results["ids"]:
                    return 0

                to_delete = []
                now = datetime.now()

                for i, mem_id in enumerate(results["ids"]):
                    meta = results["metadatas"][i] if results["metadatas"] else {}
                    importance = meta.get("importance", 0.5)
                    created_str = meta.get("created_at", "")
                    decayed = self._compute_decay(importance, created_str, now)

                    # 衰减后重要性 < 0.05 → 删除
                    if decayed < 0.05:
                        to_delete.append(mem_id)

                if to_delete:
                    self._collection.delete(ids=to_delete)
                    logger.info(f"语义记忆衰减清理: 删除 {len(to_delete)} 条")

                return len(to_delete)
            except Exception as e:
                logger.warning(f"语义记忆衰减失败: {e}")
                return 0

        return self._with_lock(_decay)


# 全局单例
semantic_memory = SemanticMemory()
