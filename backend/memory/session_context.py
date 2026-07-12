"""
Layer 1: 会话上下文 (Session Context)

存储：内存 dict（模拟 Redis）
内容：当前会话 ID、当前论文 ID、实时对话轮次
生命周期：会话级别，断开后自动清理
查询优先级：最高
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Optional

from config.settings import ENABLE_MEMORY_LOCK

logger = logging.getLogger(__name__)


class SessionContext:
    """
    会话上下文管理器

    存储当前会话的即时状态信息，提供最高优先级的查询。
    """

    def __init__(self):
        self._sessions: dict[str, dict] = {}
        self._lock = threading.Lock() if ENABLE_MEMORY_LOCK else None

    def _with_lock(self, func, *args, **kwargs):
        """线程安全包装"""
        if self._lock:
            with self._lock:
                return func(*args, **kwargs)
        return func(*args, **kwargs)

    # ==================== 会话管理 ====================

    def create_session(self, session_id: str, user_id: str = "default") -> dict:
        """创建新会话"""
        def _create():
            if session_id in self._sessions:
                logger.debug(f"会话已存在: {session_id}")
                return self._sessions[session_id]

            self._sessions[session_id] = {
                "session_id": session_id,
                "user_id": user_id,
                "current_paper_id": None,
                "current_paper_title": None,
                "previous_paper_id": None,
                "previous_paper_title": None,
                "turn_count": 0,
                "created_at": datetime.now().isoformat(),
                "last_active": datetime.now().isoformat(),
                "websocket_connections": 0,
            }
            logger.info(f"会话创建: {session_id}")
            return self._sessions[session_id]

        return self._with_lock(_create)

    def destroy_session(self, session_id: str) -> None:
        """销毁会话"""
        def _destroy():
            if session_id in self._sessions:
                del self._sessions[session_id]
                logger.info(f"会话销毁: {session_id}")
        self._with_lock(_destroy)

    def get_session(self, session_id: str) -> Optional[dict]:
        """获取会话信息"""
        def _get():
            session = self._sessions.get(session_id)
            if session:
                session["last_active"] = datetime.now().isoformat()
            return session
        return self._with_lock(_get)

    # ==================== 论文状态管理 ====================

    def get_current_paper(self, session_id: str) -> tuple[Optional[str], Optional[str]]:
        """获取当前阅读论文 (paper_id, paper_title)"""
        session = self.get_session(session_id)
        if not session:
            return None, None
        return session.get("current_paper_id"), session.get("current_paper_title")

    def update_paper(
        self,
        session_id: str,
        paper_id: str,
        paper_title: str = "",
    ) -> None:
        """更新当前阅读论文（自动保存旧论文为 previous）"""
        def _update():
            session = self._sessions.get(session_id)
            if not session:
                logger.warning(f"会话不存在: {session_id}")
                return

            # 保存旧论文为 previous
            old_id = session.get("current_paper_id")
            old_title = session.get("current_paper_title")
            if old_id and old_id != paper_id:
                session["previous_paper_id"] = old_id
                session["previous_paper_title"] = old_title
                logger.info(f"论文切换: {old_id} → {paper_id}")

            session["current_paper_id"] = paper_id
            session["current_paper_title"] = paper_title
            session["last_active"] = datetime.now().isoformat()

        self._with_lock(_update)

    # ==================== 对话轮次 ====================

    def add_turn(self, session_id: str) -> int:
        """增加对话轮次，返回当前轮次数"""
        def _add():
            session = self._sessions.get(session_id)
            if session:
                session["turn_count"] += 1
                session["last_active"] = datetime.now().isoformat()
                return session["turn_count"]
            return 0
        return self._with_lock(_add)

    def get_turn_count(self, session_id: str) -> int:
        """获取当前对话轮次"""
        session = self.get_session(session_id)
        if not session:
            return 0
        return session.get("turn_count", 0)

    # ==================== WebSocket 连接 ====================

    def register_connection(self, session_id: str) -> int:
        """注册 WebSocket 连接，返回当前连接数"""
        def _reg():
            session = self._sessions.get(session_id)
            if session:
                session["websocket_connections"] += 1
            return session.get("websocket_connections", 0) if session else 0
        return self._with_lock(_reg)

    def unregister_connection(self, session_id: str) -> int:
        """注销 WebSocket 连接"""
        def _unreg():
            session = self._sessions.get(session_id)
            if session:
                session["websocket_connections"] = max(0, session["websocket_connections"] - 1)
            return session.get("websocket_connections", 0) if session else 0
        return self._with_lock(_unreg)

    def get_active_sessions(self) -> list[str]:
        """获取所有活跃会话 ID"""
        return list(self._sessions.keys())


# 全局单例
session_context = SessionContext()
