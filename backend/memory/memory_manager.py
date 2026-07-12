"""
Memory Manager — 四层分层记忆统一编排器

负责四层记忆的读写调度、Policy 管控、Token 预算控制。

读取优先级: L1 > L2 > L3 > L4
写入策略: L1 实时 → L2 即时 → L3/L4 异步
Token 预算: L1+L2 ≤ 500 tokens, L3 ≤ 600 tokens, 总计 ≤ 2048 tokens
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Optional

from backend.memory.session_context import session_context
from backend.memory.user_profile import user_profile
from backend.memory.semantic_memory import semantic_memory
from backend.memory.ledger import process_ledger
from backend.memory.sliding_window import sliding_window
from config.settings import (
    MAX_INPUT_LENGTH, MEMORY_MAX_TOKENS, MEMORY_SUMMARY_ENABLED,
    MEMORY_SKILL_TRIGGER_COUNT, MEMORY_DECAY_LAMBDA, ENABLE_MEMORY_LOCK,
)

logger = logging.getLogger(__name__)


class MemoryManager:
    """
    四层分层记忆统一管理器

    ┌─────────────────────────────────────┐
    │  L1: Session Context (内存 dict)     │  当前论文状态、对话轮次
    │  L2: User Profile (JSON 文件)        │  用户偏好、阅读历史
    │  L3: Semantic Memory (ChromaDB)      │  对话摘要、历史洞察
    │  L4: Process Ledger (SQLite)         │  完整对话日志、双时间模型
    └─────────────────────────────────────┘
    """

    def __init__(self):
        self.l1 = session_context
        self.l2 = user_profile
        self.l3 = semantic_memory
        self.l4 = process_ledger
        self.short_term = sliding_window
        self.max_tokens = MEMORY_MAX_TOKENS
        self._lock = threading.Lock() if ENABLE_MEMORY_LOCK else None

    def _with_lock(self, func, *args, **kwargs):
        if self._lock:
            with self._lock:
                return func(*args, **kwargs)
        return func(*args, **kwargs)

    # ==================== 写策略 ====================

    def record_message(self, session_id: str, role: str, content: str, user_id: str = "default") -> None:
        """
        记录对话消息（写策略入口）

        - L1: 更新论文状态（如果是 paper_search 结果中包含 paper_id）
        - 短期记忆: 添加消息到 SlidingWindow
        - L4: 追加到过程账本
        """
        # 输入校验
        if not content or not isinstance(content, str):
            logger.warning(f"空/无效消息被拒绝: role={role}, content_type={type(content).__name__}")
            return
        if len(content) > MAX_INPUT_LENGTH:
            logger.warning(f"消息过长被截断: {len(content)} chars")
            content = content[:MAX_INPUT_LENGTH] + "..."

        # L1: 增加对话轮次
        session = self.l1.get_session(session_id)
        if not session:
            self.l1.create_session(session_id, user_id)

        self.l1.add_turn(session_id)
        self.short_term.add(role, content)

        # L4: 追加到账本
        self.l4.append_entry(
            session_id=session_id,
            event_type="user_message" if role == "user" else "agent_reply",
            content={"role": role, "content": content[:500]},
            importance=0.6 if role == "user" else 0.4,
        )

    def record_tool_call(
        self,
        session_id: str,
        tool_name: str,
        tool_input: dict,
        tool_result: str,
        success: bool = True,
    ) -> None:
        """记录工具调用"""
        self.l4.append_entry(
            session_id=session_id,
            event_type="tool_call",
            content={
                "tool_name": tool_name,
                "tool_input": tool_input,
                "tool_result_preview": tool_result[:300],
            },
            importance=0.7,
            metadata={"success": success},
        )

    def update_current_paper(self, session_id: str, paper_id: str, paper_title: str = "") -> None:
        """更新当前阅读论文（双时间模型驱动）"""
        # L4: 使旧论文状态失效
        self.l4.invalidate(session_id, event_type="paper_switch")

        # L1: 更新会话上下文
        self.l1.update_paper(session_id, paper_id, paper_title)

        # L2: 记录阅读历史
        if paper_title:
            self.l2.add_reading_record("default", paper_id, paper_title)

        # L4: 记录论文切换事件
        self.l4.append_entry(
            session_id=session_id,
            event_type="paper_switch",
            content={"paper_id": paper_id, "paper_title": paper_title},
            importance=0.8,
        )

    async def on_session_end(self, session_id: str, user_id: str = "default") -> None:
        """
        会话结束时触发

        - L3: 生成语义摘要并向量化存储
        - L4: 标记会话完成
        """
        if not MEMORY_SUMMARY_ENABLED:
            return

        try:
            # 获取完整对话
            messages = self.short_term.get_all()
            if len(messages) < 2:
                return

            # 生成 LLM 摘要（简化版：拼接前 N 条消息作为摘要）
            summary_text = self._generate_summary(messages)

            # L3: 存储语义记忆
            self.l3.add_summary(
                user_id=user_id,
                session_id=session_id,
                summary=summary_text,
                importance=0.6,
                metadata={
                    "message_count": len(messages),
                    "turns": self.l1.get_turn_count(session_id),
                },
            )

            # L4: 标记会话结束
            self.l4.append_entry(
                session_id=session_id,
                event_type="session_end",
                content={"summary": summary_text[:300], "message_count": len(messages)},
                importance=0.5,
            )

            logger.info(f"会话结束处理完成: {session_id}")
        except Exception as e:
            logger.warning(f"会话结束处理失败: {e}")

    def _generate_summary(self, messages: list[dict]) -> str:
        """生成对话摘要（简化版）"""
        parts = []
        for msg in messages[-10:]:  # 取最近 10 条
            role = msg.get("role", "unknown")
            content = msg.get("content", "")[:200]
            parts.append(f"[{role}] {content}")
        return "\n".join(parts)

    # ==================== 读策略 ====================

    def assemble_context(
        self,
        session_id: str,
        user_id: str = "default",
        current_query: Optional[str] = None,
        max_tokens: Optional[int] = None,
    ) -> dict:
        """
        按优先级组装记忆上下文（用于注入 Prompt）

        查询策略:
        - L1: 当前论文状态（最高优先级）
        - L2: 用户偏好
        - L3: 语义相关历史（如果提供了 current_query）
        - 短期记忆: 最近对话

        Token 预算:
        - L1+L2 结构化数据 ≤ 500 tokens
        - L3 语义命中 ≤ 3 条，每条 ≤ 200 tokens
        - 总计 ≤ MEMORY_MAX_TOKENS (2048)
        """
        max_tokens = max_tokens or self.max_tokens
        context_parts: list[str] = []

        # L1: 会话上下文
        l1_context = self._read_l1(session_id)
        if l1_context:
            context_parts.append(l1_context)

        # L2: 用户画像
        l2_context = self._read_l2(user_id)
        if l2_context:
            context_parts.append(l2_context)

        # L3: 语义记忆（仅在有关键查询时检索）
        l3_context = ""
        if current_query:
            l3_context = self._read_l3(current_query, user_id)
            if l3_context:
                context_parts.append(l3_context)

        # 短期记忆
        short_term_context = self._read_short_term()

        result = {
            "structured_context": "\n\n".join(context_parts),
            "conversation_history": short_term_context,
            "paper_id": self.l1.get_current_paper(session_id)[0],
            "paper_title": self.l1.get_current_paper(session_id)[1],
            "previous_paper_id": None,
            "previous_paper_title": None,
        }

        # 获取 previous paper
        session = self.l1.get_session(session_id)
        if session:
            result["previous_paper_id"] = session.get("previous_paper_id")
            result["previous_paper_title"] = session.get("previous_paper_title")

        return result

    def _read_l1(self, session_id: str) -> str:
        """读取 L1 会话上下文"""
        paper_id, paper_title = self.l1.get_current_paper(session_id)
        turns = self.l1.get_turn_count(session_id)

        if not paper_id:
            return ""

        return (
            f"[会话状态] 当前论文: {paper_title or '未知'} ({paper_id}), "
            f"对话轮次: {turns}"
        )

    def _read_l2(self, user_id: str) -> str:
        """读取 L2 用户画像"""
        prefs = self.l2.get_preferences(user_id)
        history = self.l2.get_reading_history(user_id, limit=5)

        parts = []

        domains = prefs.get("domains", [])
        if domains:
            parts.append(f"偏好领域: {', '.join(domains)}")

        if history:
            recent = ", ".join(h.get("title", "")[:30] for h in history[:3] if h.get("title"))
            if recent:
                parts.append(f"最近阅读: {recent}")

        return "\n".join(parts) if parts else ""

    def _read_l3(self, query: str, user_id: str) -> str:
        """读取 L3 语义记忆"""
        try:
            memories = self.l3.search_memories(
                query=query,
                user_id=user_id,
                top_k=3,
                min_importance=0.15,
            )

            if not memories:
                return ""

            parts = []
            for i, mem in enumerate(memories):
                summary = mem.get("summary", "")
                # Token 预算控制：每条 ≤ 200 字符
                truncated = summary[:200]
                parts.append(f"[历史洞察 {i + 1}] {truncated}")

            return "\n".join(parts)
        except Exception:
            return ""

    def _read_short_term(self) -> list[dict]:
        """读取短期记忆"""
        return self.short_term.get_context(max_messages=10)

    # ==================== 淘汰策略 ====================

    def evict(self) -> None:
        """
        执行全局淘汰

        - L3: 衰减并删除低价值记忆
        - L4: 归档过期记录
        - 短期记忆: 自动 TTL 过期
        """
        try:
            # L3 衰减
            deleted = self.l3.decay_scores()
            if deleted > 0:
                logger.info(f"L3 语义记忆淘汰: {deleted} 条")

            # L4 归档
            archived = self.l4.archive_old()
            if archived > 0:
                logger.info(f"L4 过程账本归档: {archived} 条")

            # 短期记忆自动过期（内置于 SlidingWindowMemory）
        except Exception as e:
            logger.warning(f"记忆淘汰失败: {e}")

    # ==================== Skill 自动提取 ====================

    async def extract_skill(self, session_id: str) -> Optional[dict]:
        """
        从过程账本中识别重复业务流程，自动提取 Skill

        触发条件: 同一工具调用序列在最近 10 条会话中出现 ≥ 3 次
        """
        try:
            sequences = self.l4.query_tool_sequences(session_id=session_id, limit=50)
            if len(sequences) < 3:
                return None

            # 提取工具序列模式
            patterns = self._find_patterns(sequences)
            if not patterns:
                return None

            # 找到超过阈值的模式
            for pattern, count in patterns.items():
                if count >= MEMORY_SKILL_TRIGGER_COUNT:
                    skill_name = "_".join(pattern.split("→"))
                    logger.info(f"发现可复用 Skill: {skill_name} (出现 {count} 次)")

                    return {
                        "name": f"auto_{skill_name}",
                        "trigger": f"执行 {pattern.replace('→', ' → ')}",
                        "steps": pattern.split("→"),
                        "success_count": count,
                        "extracted_at": datetime.now().isoformat(),
                    }

            return None
        except Exception as e:
            logger.warning(f"Skill 提取失败: {e}")
            return None

    def _find_patterns(self, sequences: list[dict]) -> dict[str, int]:
        """从工具调用序列中识别重复模式"""
        # 提取工具名序列
        tools = []
        for s in sequences:
            tool_name = s.get("tool_name", "")
            if tool_name:
                tools.append(tool_name)

        if len(tools) < 3:
            return {}

        # 查找长度为 2-4 的重复子序列
        patterns: dict[str, int] = {}
        for length in range(2, min(5, len(tools) + 1)):
            for i in range(len(tools) - length + 1):
                pattern = "→".join(tools[i:i + length])
                patterns[pattern] = patterns.get(pattern, 0) + 1

        return patterns

    # ==================== 清理 ====================

    def cleanup_session(self, session_id: str) -> None:
        """清理会话（L1 销毁 + 短期记忆清空）"""
        self.l1.destroy_session(session_id)
        self.short_term.clear()
        logger.info(f"会话清理完成: {session_id}")


# 全局单例
memory_manager = MemoryManager()
