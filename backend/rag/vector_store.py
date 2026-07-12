"""
ChromaDB 向量存储管理
"""
import logging
import os
import shutil
from typing import Optional

import chromadb
from chromadb.config import Settings as ChromaSettings

from config.settings import CHROMA_PERSIST_DIR

logger = logging.getLogger(__name__)

COLLECTION_NAME = "paper_chunks"


class VectorStore:
    """ChromaDB 向量存储管理器"""

    def __init__(self):
        self._client: Optional[chromadb.PersistentClient] = None
        self._collection: Optional[chromadb.Collection] = None

    def _get_client(self) -> chromadb.PersistentClient:
        if self._client is None:
            os.makedirs(CHROMA_PERSIST_DIR, exist_ok=True)
            self._client = chromadb.PersistentClient(
                path=CHROMA_PERSIST_DIR,
                settings=ChromaSettings(anonymized_telemetry=False),
            )
        return self._client

    def get_collection(self) -> chromadb.Collection:
        if self._collection is None:
            client = self._get_client()
            try:
                self._collection = client.get_collection(COLLECTION_NAME)
                # 验证集合可用性: 尝试简单查询
                self._collection.count()
            except Exception as e:
                error_msg = str(e).lower()
                if "hnsw" in error_msg or "segment" in error_msg or "corrupt" in error_msg:
                    logger.warning(f"ChromaDB 索引损坏，自动重建: {str(e)[:120]}")
                    self._force_reset_collection()
                else:
                    self._collection = client.create_collection(
                        name=COLLECTION_NAME,
                        metadata={"hnsw:space": "cosine"},
                    )
                    logger.info(f"创建新集合: {COLLECTION_NAME}")
        return self._collection

    def _force_reset_collection(self):
        """强制重置集合（清除损坏的索引）"""
        client = self._get_client()
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
        self._collection = None
        # 删除持久化目录
        persist_dir = os.path.join(CHROMA_PERSIST_DIR)
        if os.path.exists(persist_dir):
            import shutil
            shutil.rmtree(persist_dir, ignore_errors=True)
            os.makedirs(persist_dir, exist_ok=True)
        # 重新创建
        self._client = None
        client = self._get_client()
        self._collection = client.create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("ChromaDB 已重置重建")

    def add_documents(
        self,
        ids: list[str],
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict],
    ) -> None:
        """添加文档到向量库"""
        collection = self.get_collection()
        collection.add(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        logger.info(f"已添加 {len(ids)} 条文档到向量库")

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        paper_id: Optional[str] = None,
    ) -> list[dict]:
        """语义搜索"""
        collection = self.get_collection()

        where_filter = None
        if paper_id:
            where_filter = {"paper_id": paper_id}

        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        formatted = []
        if results["ids"] and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                formatted.append({
                    "id": doc_id,
                    "content": results["documents"][0][i] if results["documents"] else "",
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if results["distances"] else 0,
                })
        return formatted

    def delete_by_paper(self, paper_id: str) -> None:
        """删除指定论文的所有文档"""
        try:
            collection = self.get_collection()
            # 检查集合中是否有数据
            try:
                count = collection.count()
                if count == 0:
                    return  # 空集合，无需删除
            except Exception:
                return  # 无法获取 count，跳过

            collection.delete(where={"paper_id": paper_id})
            logger.info(f"已删除论文 {paper_id} 的向量数据")
        except Exception as e:
            logger.warning(f"删除论文 {paper_id} 失败: {str(e)[:120]}")

    def get_all_papers(self) -> list[dict]:
        """获取所有已入库的论文列表"""
        try:
            collection = self.get_collection()
            # 检查集合是否为空
            try:
                if collection.count() == 0:
                    return []
            except Exception:
                return []

            results = collection.get(include=["metadatas"])
            papers = {}
            if results["metadatas"]:
                for meta in results["metadatas"]:
                    if meta and "paper_id" in meta:
                        pid = meta["paper_id"]
                        if pid not in papers:
                            papers[pid] = {
                                "paper_id": pid,
                                "title": meta.get("title", "未知"),
                                "filename": meta.get("filename", "未知"),
                                "page_count": meta.get("page_count", 0),
                            }
            return list(papers.values())
        except Exception as e:
            logger.warning(f"获取论文列表失败: {str(e)[:120]}")
            return []

    def reset(self) -> None:
        """重置数据库"""
        self._force_reset_collection()


# 全局单例
vector_store = VectorStore()
