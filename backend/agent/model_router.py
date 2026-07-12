"""
模型路由 — 根据任务复杂度自动选择模型
"""
import logging

from config.settings import DEFAULT_MODEL, FALLBACK_MODEL, LIGHT_MODEL

logger = logging.getLogger(__name__)

# 简单任务关键词（使用轻量模型）
SIMPLE_TASK_KEYWORDS = [
    "你好", "谢谢", "再见", "帮助", "help",
    "hello", "hi", "thanks", "bye",
]

# 复杂任务关键词（使用主力模型）
COMPLEX_TASK_KEYWORDS = [
    "论文", "paper", "分析", "总结", "对比",
    "方法", "实验", "结果", "创新", "贡献",
    "解释", "术语", "文献", "引用", "图谱",
    "analyze", "summarize", "compare", "method",
    "experiment", "contribution", "explain",
]


class ModelRouter:
    """根据任务复杂度选择模型"""

    @staticmethod
    def route(user_message: str, deepseek_available: bool = True) -> str:
        """
        路由模型选择

        Args:
            user_message: 用户消息
            deepseek_available: DeepSeek API 是否可用

        Returns:
            模型名
        """
        msg_lower = user_message.lower().strip()

        # 简单问候 → 轻量模型
        if any(kw in msg_lower for kw in SIMPLE_TASK_KEYWORDS):
            if len(user_message) < 20:
                logger.info(f"路由到轻量模型: {LIGHT_MODEL}")
                return LIGHT_MODEL

        # 复杂任务 → 主力模型
        if any(kw in msg_lower for kw in COMPLEX_TASK_KEYWORDS):
            if deepseek_available:
                logger.info(f"路由到主力模型: {DEFAULT_MODEL}")
                return DEFAULT_MODEL
            logger.info(f"DeepSeek 不可用，路由到备选: {FALLBACK_MODEL}")
            return FALLBACK_MODEL

        # 默认 → 主力模型
        if deepseek_available:
            return DEFAULT_MODEL
        return FALLBACK_MODEL

    @staticmethod
    def get_fallback() -> str:
        """获取降级模型"""
        return FALLBACK_MODEL


# 全局单例
model_router = ModelRouter()