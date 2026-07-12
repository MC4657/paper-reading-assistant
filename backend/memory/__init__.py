"""
Memory 模块 — v3.0 四层分层记忆架构

四层架构:
- L1 SessionContext: 会话上下文（内存 dict）
- L2 UserProfile: 结构化用户画像（JSON 文件持久化）
- L3 SemanticMemory: 语义记忆/对话摘要（ChromaDB 向量存储）
- L4 ProcessLedger: 过程账本（SQLite + 双时间模型）

编排:
- MemoryManager: 四层统一读写 + Policy 管控 + Token 预算
- SlidingWindowMemory: 短期滑动窗口记忆（增强版，线程安全）
"""

from backend.memory.sliding_window import SlidingWindowMemory, sliding_window
from backend.memory.session_context import SessionContext, session_context
from backend.memory.user_profile import UserProfile, user_profile
from backend.memory.semantic_memory import SemanticMemory, semantic_memory
from backend.memory.ledger import ProcessLedger, process_ledger
from backend.memory.memory_manager import MemoryManager, memory_manager

__all__ = [
    # 四层存储
    "SessionContext", "session_context",
    "UserProfile", "user_profile",
    "SemanticMemory", "semantic_memory",
    "ProcessLedger", "process_ledger",
    # 编排与辅助
    "MemoryManager", "memory_manager",
    "SlidingWindowMemory", "sliding_window",
]
