"""
Cross-Encoder 精排器 — 对检索候选进行深度语义重排序

使用 BAAI/bge-reranker-v2-m3 模型对 (query, document) 对进行逐对评分。
在 GPU 不可用时自动降级，使用 embedding 双塔打分作为后备方案。
"""
from __future__ import annotations

import logging
from typing import Optional

import numpy as np

from config.settings import RERANKER_MODEL, RERANKER_ENABLED
from backend.rag.embedder import embed_text

logger = logging.getLogger(__name__)

_reranker_model = None
_reranker_tokenizer = None
_reranker_device = None


class Reranker:
    """Cross-Encoder 精排器"""

    def __init__(self):
        self.enabled = RERANKER_ENABLED
        self.model_name = RERANKER_MODEL

    def rerank(
        self,
        query: str,
        candidates: list[dict],
        top_k: int = 5,
    ) -> list[dict]:
        """
        对检索候选进行精排

        Args:
            query: 查询文本
            candidates: 候选结果列表 [{"id": str, "content": str, "score": float, ...}, ...]
            top_k: 返回结果数

        Returns:
            重新排序后的结果列表
        """
        if not candidates:
            return []

        if len(candidates) <= top_k:
            return candidates

        try:
            if self.enabled:
                return self._cross_encoder_rerank(query, candidates, top_k)
            else:
                return self._fallback_rerank(query, candidates, top_k)
        except Exception as e:
            logger.warning(f"精排失败，使用后备方案: {e}")
            return self._fallback_rerank(query, candidates, top_k)

    def _cross_encoder_rerank(
        self,
        query: str,
        candidates: list[dict],
        top_k: int,
    ) -> list[dict]:
        """使用 Cross-Encoder 进行精排"""
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        model, tokenizer, device = self._get_reranker_model()

        # 构建 (query, document) 对
        pairs = []
        for c in candidates:
            content = c.get("content", "")
            # 截断过长文本（reranker 模型通常 max_length=512）
            truncated = content[:1800]  # 中文约 900 tokens
            pairs.append([query, truncated])

        # 批量编码
        encoded = tokenizer(
            pairs,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors="pt",
        )

        if device == "cuda":
            encoded = {k: v.to(device) for k, v in encoded.items()}

        # 推理
        with torch.no_grad():
            scores = model(**encoded, return_dict=True)
            # bge-reranker 使用 logits
            if hasattr(scores, "logits"):
                scores = scores.logits.view(-1).cpu().numpy()
            else:
                scores = scores[0].view(-1).cpu().numpy()

        # 按分数排序
        for i, c in enumerate(candidates):
            c["rerank_score"] = float(scores[i]) if i < len(scores) else 0.0

        candidates.sort(key=lambda x: x.get("rerank_score", 0), reverse=True)
        return candidates[:top_k]

    def _fallback_rerank(
        self,
        query: str,
        candidates: list[dict],
        top_k: int,
    ) -> list[dict]:
        """后备方案：使用 embedding 相似度进行双塔打分"""
        try:
            query_emb = np.array(embed_text(query))

            for c in candidates:
                content_emb = np.array(embed_text(c.get("content", "")))
                similarity = float(np.dot(query_emb, content_emb))
                c["rerank_score"] = max(0.0, min(1.0, similarity))

            candidates.sort(key=lambda x: x.get("rerank_score", 0), reverse=True)
            return candidates[:top_k]
        except Exception:
            # 最终降级：保持原分数排序
            candidates.sort(key=lambda x: x.get("score", 0), reverse=True)
            return candidates[:top_k]

    def _get_reranker_model(self):
        """懒加载 Cross-Encoder 模型"""
        global _reranker_model, _reranker_tokenizer, _reranker_device

        if _reranker_model is not None:
            return _reranker_model, _reranker_tokenizer, _reranker_device

        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        import os

        os.environ.setdefault("HF_HOME", "D:\\huggingface_cache")
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

        _reranker_device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"加载 Reranker 模型: {self.model_name} ({_reranker_device.upper()})")

        _reranker_tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        _reranker_model = AutoModelForSequenceClassification.from_pretrained(self.model_name)
        _reranker_model.eval()
        _reranker_model.to(_reranker_device)

        logger.info(f"Reranker 模型加载完成 ({_reranker_device.upper()})")
        return _reranker_model, _reranker_tokenizer, _reranker_device


# 全局单例
reranker = Reranker()
