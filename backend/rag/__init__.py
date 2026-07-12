"""
RAG 模块 — v3.0 优化

导出：
- Chunker: 语义感知分块器 (Chunking 2.0)
- Retriever: 多路检索 + BM25 + RRF 融合 + 重排序
- Reranker: Cross-Encoder 精排器
- RAGPipeline: 总流水线（索引 + 检索）
- QueryRewriter: Query 改写 + 语义守卫
- RAGEvaluator: RAG 质量评估框架
- Embedding 服务（懒加载）
- VectorStore: ChromaDB 向量存储
"""

from backend.rag.chunker import Chunker
from backend.rag.retriever import Retriever, retriever
from backend.rag.reranker import Reranker, reranker
from backend.rag.rag_pipeline import RAGPipeline, rag_pipeline
from backend.rag.query_rewriter import QueryRewriter, query_rewriter
from backend.rag.evaluator import RAGEvaluator, rag_evaluator
from backend.rag.embedder import embed_text, embed_texts, get_embedding_dim
from backend.rag.vector_store import VectorStore, vector_store

__all__ = [
    "Chunker",
    "Retriever", "retriever",
    "Reranker", "reranker",
    "RAGPipeline", "rag_pipeline",
    "QueryRewriter", "query_rewriter",
    "RAGEvaluator", "rag_evaluator",
    "embed_text", "embed_texts", "get_embedding_dim",
    "VectorStore", "vector_store",
]
