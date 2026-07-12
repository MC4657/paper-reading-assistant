"""
短期记忆 — 滑动窗口 deque（增强版）

v3.0 改进：
- 线程安全（threading.Lock）
- 输入校验（空值拒绝、长度控制）
- 适配 MemoryManager 编排
"""
from collections import deque
import logging
import threading
from datetime import datetime, timedelta
from typing import Optional

from config.settings import ENABLE_MEMORY_LOCK, MAX_INPUT_LENGTH

logger = logging.getLogger(__name__)


class SlidingWindowMemory:
    """
    滑动窗口记忆系统

    Phase C: 作为 L1 补充的暂存区，与四层记忆协作
    """

    def __init__(self, max_size: int = 20, ttl_minutes: int = 30):
        self.max_size = max_size
        self.ttl = timedelta(minutes=ttl_minutes)
        self._messages: deque = deque(maxlen=max_size)
        self._lock = threading.Lock() if ENABLE_MEMORY_LOCK else None

    def _with_lock(self, func, *args, **kwargs):
        """线程安全包装"""
        if self._lock:
            with self._lock:
                return func(*args, **kwargs)
        return func(*args, **kwargs)

    def add(self, role: str, content: str) -> None:
        """
        添加消息到记忆

        输入校验：
        - 空内容拒绝并记录 WARNING
        - 超长内容自动截断
        """
        # 空值校验
        if not content or not isinstance(content, str) or not content.strip():
            logger.warning(f"空消息被拒绝: role={role}")
            return

        # 长度控制
        if len(content) > MAX_INPUT_LENGTH:
            logger.warning(f"消息过长被截断: {len(content)} → {MAX_INPUT_LENGTH}")
            content = content[:MAX_INPUT_LENGTH]

        def _add():
            self._clean_expired()
            self._messages.append({
                "role": role,
                "content": content,
                "timestamp": datetime.now(),
            })
            logger.debug(f"记忆已添加: {role} ({len(self._messages)}/{self.max_size})")

        self._with_lock(_add)

    def get_context(self, max_messages: int = 10) -> list[dict]:
        """
        获取上下文消息（用于注入 Prompt）

        Returns:
            [{"role": "user/assistant", "content": "..."}, ...]
        """
        def _get():
            self._clean_expired()
            recent = list(self._messages)[-max_messages:]
            return [
                {"role": m["role"], "content": m["content"]}
                for m in recent
            ]
        return self._with_lock(_get)

    def get_all(self) -> list[dict]:
        """获取所有消息"""
        def _get():
            self._clean_expired()
            return list(self._messages)
        return self._with_lock(_get)

    def clear(self) -> None:
        """清空记忆"""
        def _clear():
            self._messages.clear()
            logger.info("记忆已清空")
        self._with_lock(_clear)

    def _clean_expired(self) -> None:
        """清理过期消息"""
        now = datetime.now()
        self._messages = deque(
            [m for m in self._messages if now - m["timestamp"] < self.ttl],
            maxlen=self.max_size,
        )

    def __len__(self) -> int:
        return len(self._messages)

    def get_summary_context(self) -> str:
        """获取简短的上下文摘要（用于日志/调试）"""
        msgs = self._with_lock(lambda: list(self._messages)[-5:])
        return " | ".join(
            f"[{m['role']}] {m['content'][:50]}"
            for m in msgs
        )


# 全局单例
sliding_window = SlidingWindowMemory()
