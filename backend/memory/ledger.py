"""
Layer 4: 过程账本 (Process Ledger)

存储：SQLite 本地文件
内容：原始对话记录 + 工具调用轨迹 + 双时间模型 (Transaction Time + Valid Time)
生命周期：永久追加，支持按时间范围归档/删除
查询方式：时间范围扫描 + 条件过滤
"""
from __future__ import annotations

import json
import logging
import hashlib
import sqlite3
import threading
from datetime import datetime, timedelta
from typing import Optional

from config.settings import (
    MEMORY_LEDGER_DB, MEMORY_ARCHIVE_DAYS, MEMORY_DELETE_DAYS,
    MEMORY_ARCHIVE_DIR, SQLITE_WAL_MODE, ENABLE_MEMORY_LOCK,
)

logger = logging.getLogger(__name__)


class ProcessLedger:
    """
    过程账本 — 双时间模型持久化存储

    每条记录携带：
    - transaction_time: 写入系统的物理时间
    - valid_start / valid_end: 业务有效时间范围 (null = 当前仍有效)
    """

    def __init__(self, db_path: str = MEMORY_LEDGER_DB):
        self.db_path = db_path
        self._lock = threading.Lock() if ENABLE_MEMORY_LOCK else None
        self._init_db()

    def _with_lock(self, func, *args, **kwargs):
        if self._lock:
            with self._lock:
                return func(*args, **kwargs)
        return func(*args, **kwargs)

    def _init_db(self) -> None:
        """初始化数据库表结构"""
        conn = sqlite3.connect(self.db_path)
        try:
            # 启用 WAL 模式提升并发性能
            if SQLITE_WAL_MODE:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=NORMAL")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS ledger (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    content_json TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    transaction_time TEXT NOT NULL,
                    valid_start TEXT NOT NULL,
                    valid_end TEXT,
                    importance REAL DEFAULT 0.5,
                    metadata_json TEXT DEFAULT '{}'
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_ledger_session
                ON ledger(session_id, transaction_time)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_ledger_type_valid
                ON ledger(event_type, valid_end)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_ledger_transaction
                ON ledger(transaction_time)
            """)
            conn.commit()
        finally:
            conn.close()

    def append_entry(
        self,
        session_id: str,
        event_type: str,
        content: dict,
        valid_start: Optional[str] = None,
        importance: float = 0.5,
        metadata: Optional[dict] = None,
    ) -> str:
        """
        追加一条账本记录

        Args:
            session_id: 会话 ID
            event_type: 事件类型 (user_message / agent_reply / tool_call / paper_switch / error)
            content: 事件内容（可序列化的 dict）
            valid_start: 业务有效开始时间 (ISO format), None 则用当前时间
            importance: 重要性评分 0-1
            metadata: 额外元数据

        Returns:
            记录 ID
        """
        import uuid

        entry_id = f"ledger_{uuid.uuid4().hex[:12]}"
        now = datetime.now().isoformat()
        valid_start = valid_start or now
        content_json = json.dumps(content, ensure_ascii=False)
        content_hash = hashlib.sha256(content_json.encode()).hexdigest()
        metadata_json = json.dumps(metadata or {}, ensure_ascii=False)

        def _insert():
            conn = sqlite3.connect(self.db_path)
            try:
                conn.execute(
                    """INSERT INTO ledger
                    (id, session_id, event_type, content_json, content_hash,
                     transaction_time, valid_start, valid_end, importance, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)""",
                    (entry_id, session_id, event_type, content_json, content_hash,
                     now, valid_start, importance, metadata_json),
                )
                conn.commit()
            except Exception as e:
                logger.error(f"账本写入失败: {e}")
                raise
            finally:
                conn.close()

        self._with_lock(_insert)
        logger.debug(f"账本记录已写入: {entry_id} ({event_type})")
        return entry_id

    def query_by_session(
        self,
        session_id: str,
        event_type: Optional[str] = None,
        limit: int = 100,
        since: Optional[str] = None,
    ) -> list[dict]:
        """按会话查询记录"""
        def _query():
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                query = "SELECT * FROM ledger WHERE session_id = ?"
                params = [session_id]

                if event_type:
                    query += " AND event_type = ?"
                    params.append(event_type)

                # 只查当前有效的记录
                query += " AND valid_end IS NULL"

                if since:
                    query += " AND transaction_time >= ?"
                    params.append(since)

                query += " ORDER BY transaction_time DESC LIMIT ?"
                params.append(limit)

                rows = conn.execute(query, params).fetchall()
                return [
                    {
                        "id": row["id"],
                        "session_id": row["session_id"],
                        "event_type": row["event_type"],
                        "content": json.loads(row["content_json"]),
                        "transaction_time": row["transaction_time"],
                        "valid_start": row["valid_start"],
                        "valid_end": row["valid_end"],
                        "importance": row["importance"],
                        "content_hash": row["content_hash"],
                    }
                    for row in rows
                ]
            finally:
                conn.close()

        return self._with_lock(_query)

    def query_tool_sequences(
        self,
        session_id: Optional[str] = None,
        limit: int = 50,
    ) -> list[dict]:
        """查询工具调用序列（用于过程记忆识别）"""
        def _query():
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                if session_id:
                    rows = conn.execute(
                        """SELECT * FROM ledger
                        WHERE event_type IN ('tool_call', 'agent_reply')
                        AND valid_end IS NULL AND session_id = ?
                        ORDER BY transaction_time DESC LIMIT ?""",
                        (session_id, limit),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """SELECT * FROM ledger
                        WHERE event_type IN ('tool_call', 'agent_reply')
                        AND valid_end IS NULL
                        ORDER BY transaction_time DESC LIMIT ?""",
                        (limit,),
                    ).fetchall()

                return [
                    {
                        "id": row["id"],
                        "session_id": row["session_id"],
                        "event_type": row["event_type"],
                        **json.loads(row["content_json"]),
                        "transaction_time": row["transaction_time"],
                    }
                    for row in rows
                ]
            finally:
                conn.close()

        return self._with_lock(_query)

    def invalidate(self, session_id: str, event_type: Optional[str] = None) -> int:
        """
        使记录失效（设置 valid_end 为当前时间）

        用于双时间模型的状态切换，例如切换论文时使旧论文状态过期。
        """
        now = datetime.now().isoformat()

        def _invalidate():
            conn = sqlite3.connect(self.db_path)
            try:
                if event_type:
                    cursor = conn.execute(
                        """UPDATE ledger SET valid_end = ?
                        WHERE session_id = ? AND event_type = ?
                        AND valid_end IS NULL""",
                        (now, session_id, event_type),
                    )
                else:
                    cursor = conn.execute(
                        """UPDATE ledger SET valid_end = ?
                        WHERE session_id = ? AND valid_end IS NULL""",
                        (now, session_id),
                    )
                conn.commit()
                affected = cursor.rowcount
                if affected > 0:
                    logger.info(f"已使 {affected} 条记录失效 (session={session_id}, type={event_type})")
                return affected
            finally:
                conn.close()

        return self._with_lock(_invalidate)

    def get_state_at(self, session_id: str, event_type: str, timestamp: str) -> Optional[dict]:
        """
        查询指定时间点的有效状态（历史回溯）

        用于查询"某时刻用户正在看哪篇论文"等场景。
        """
        def _query():
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute(
                    """SELECT * FROM ledger
                    WHERE session_id = ? AND event_type = ?
                    AND valid_start <= ?
                    AND (valid_end IS NULL OR valid_end > ?)
                    ORDER BY transaction_time DESC LIMIT 1""",
                    (session_id, event_type, timestamp, timestamp),
                ).fetchone()

                if row:
                    return {
                        "id": row["id"],
                        "session_id": row["session_id"],
                        "event_type": row["event_type"],
                        "content": json.loads(row["content_json"]),
                        "transaction_time": row["transaction_time"],
                        "valid_start": row["valid_start"],
                        "valid_end": row["valid_end"],
                    }
                return None
            finally:
                conn.close()

        return self._with_lock(_query)

    def archive_old(self, days: int = MEMORY_ARCHIVE_DAYS) -> int:
        """
        归档过期记录

        将超过指定天数的记录导出到 JSON 文件，并从数据库中删除。
        """
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        archived_count = 0

        def _archive():
            nonlocal archived_count
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                rows = conn.execute(
                    """SELECT * FROM ledger
                    WHERE transaction_time < ? AND valid_end IS NOT NULL""",
                    (cutoff,),
                ).fetchall()

                if rows:
                    # 导出到归档文件
                    archive_file = f"{MEMORY_ARCHIVE_DIR}/ledger_archive_{datetime.now().strftime('%Y%m%d')}.json"
                    archive_data = []
                    for row in rows:
                        archive_data.append({
                            "id": row["id"],
                            "session_id": row["session_id"],
                            "event_type": row["event_type"],
                            "content": json.loads(row["content_json"]),
                            "transaction_time": row["transaction_time"],
                            "valid_start": row["valid_start"],
                            "valid_end": row["valid_end"],
                        })

                    with open(archive_file, "a", encoding="utf-8") as f:
                        for item in archive_data:
                            f.write(json.dumps(item, ensure_ascii=False) + "\n")

                    # 删除已归档记录
                    conn.execute(
                        "DELETE FROM ledger WHERE transaction_time < ? AND valid_end IS NOT NULL",
                        (cutoff,),
                    )
                    conn.commit()
                    archived_count = len(rows)
                    logger.info(f"已归档 {archived_count} 条记录到 {archive_file}")

                # 删除超长期数据
                delete_cutoff = (datetime.now() - timedelta(days=MEMORY_DELETE_DAYS)).isoformat()
                conn.execute(
                    "DELETE FROM ledger WHERE transaction_time < ?",
                    (delete_cutoff,),
                )
                conn.commit()

            finally:
                conn.close()

            return archived_count

        return self._with_lock(_archive)

    def verify_integrity(self, entry_id: str) -> bool:
        """
        校验数据完整性

        通过 SHA-256 哈希验证存储的数据是否被篡改或损坏。
        """
        def _verify():
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute(
                    "SELECT content_json, content_hash FROM ledger WHERE id = ?",
                    (entry_id,),
                ).fetchone()

                if not row:
                    return False

                computed_hash = hashlib.sha256(row["content_json"].encode()).hexdigest()
                return computed_hash == row["content_hash"]
            finally:
                conn.close()

        return self._with_lock(_verify)


# 全局单例
process_ledger = ProcessLedger()
