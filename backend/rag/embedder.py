"""
Embedding 服务 — BGE 模型懒加载 + 文本向量化

注意：不使用 sentence_transformers，因为它会引入 datasets → tensorflow，
在 Windows CUDA 环境下引发 STATUS_ACCESS_VIOLATION (0xC0000005) 崩溃。
改用 transformers 原生 AutoModel + mean pooling 实现，完全避免 tensorflow 依赖链。
GPU 模式可用 — 因为避开了 tensorflow，torch CUDA 可正常使用。
"""
import os
import logging

logger = logging.getLogger(__name__)

_embedding_model = None
_embedding_tokenizer = None
_device = None


def _get_embedding_model():
    """懒加载 Embedding 模型（优先 GPU，自动降级 CPU）"""
    global _embedding_model, _embedding_tokenizer, _device

    if _embedding_model is not None:
        return _embedding_model

    os.environ.setdefault("HF_HOME", "D:\\huggingface_cache")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

    import torch
    from transformers import AutoModel, AutoTokenizer
    from config.settings import EMBEDDING_MODEL

    # 检测 GPU 可用性
    _device = "cuda" if torch.cuda.is_available() else "cpu"
    logger.info(f"Embedding 设备: {_device.upper()} (CUDA available: {torch.cuda.is_available()})")
    if _device == "cuda":
        logger.info(f"  GPU: {torch.cuda.get_device_name(0)}")

    logger.info(f"加载 Embedding 模型: {EMBEDDING_MODEL} ({_device.upper()} 模式)")

    _embedding_tokenizer = AutoTokenizer.from_pretrained(EMBEDDING_MODEL)
    _embedding_model = AutoModel.from_pretrained(EMBEDDING_MODEL)
    _embedding_model.eval()
    _embedding_model.to(_device)

    logger.info(f"Embedding 模型加载完成 ({_device.upper()})")
    return _embedding_model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """批量文本向量化（mean pooling + L2 normalize）"""
    import torch

    model = _get_embedding_model()

    # Tokenize
    encoded = _embedding_tokenizer(
        texts,
        padding=True,
        truncation=True,
        max_length=512,
        return_tensors="pt",
    )

    # 数据移到设备
    if _device == "cuda":
        encoded = {k: v.to(_device) for k, v in encoded.items()}

    # 推理
    with torch.no_grad():
        outputs = model(**{
            "input_ids": encoded["input_ids"],
            "attention_mask": encoded["attention_mask"],
        })

    # Mean pooling: weighted average over attention mask
    attention_mask = encoded["attention_mask"]  # [batch, seq_len]
    token_embeddings = outputs.last_hidden_state  # [batch, seq_len, dim]
    mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
    sum_embeddings = (token_embeddings * mask_expanded).sum(1)
    sum_mask = mask_expanded.sum(1).clamp(min=1e-9)
    mean_pooled = sum_embeddings / sum_mask

    # L2 normalize
    mean_pooled = torch.nn.functional.normalize(mean_pooled, p=2, dim=1)

    # 移回 CPU 用于序列化
    return mean_pooled.cpu().tolist()


def embed_text(text: str) -> list[float]:
    """单条文本向量化"""
    return embed_texts([text])[0]


def get_embedding_dim() -> int:
    """获取向量维度"""
    model = _get_embedding_model()
    return model.config.hidden_size
