"""
Layer 2: 结构化用户画像 (User Profile)

存储：JSON 文件持久化
内容：用户偏好领域、常用论文关键词、阅读历史、角色权限、语言偏好
生命周期：长期持久化，支持手动修改
查询方式：精确 Key-Value 查询
"""
from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime
from typing import Optional

from config.settings import MEMORY_USER_PROFILE_FILE, ENABLE_MEMORY_LOCK

logger = logging.getLogger(__name__)


class UserProfile:
    """
    结构化用户画像

    存储用户稳定偏好，独立于会话存在，支持跨会话复用。
    """

    def __init__(self, profile_file: str = MEMORY_USER_PROFILE_FILE):
        self.profile_file = profile_file
        self._lock = threading.Lock() if ENABLE_MEMORY_LOCK else None
        self._profiles: dict[str, dict] = {}
        self._load()

    def _with_lock(self, func, *args, **kwargs):
        if self._lock:
            with self._lock:
                return func(*args, **kwargs)
        return func(*args, **kwargs)

    def _load(self) -> None:
        """从文件加载用户画像"""
        if os.path.exists(self.profile_file):
            try:
                with open(self.profile_file, "r", encoding="utf-8") as f:
                    self._profiles = json.load(f)
                logger.info(f"用户画像加载完成: {len(self._profiles)} 个用户")
            except Exception as e:
                logger.warning(f"用户画像加载失败: {e}")
                self._profiles = {}
        else:
            self._profiles = {}

    def _save(self) -> None:
        """保存用户画像到文件"""
        try:
            os.makedirs(os.path.dirname(self.profile_file), exist_ok=True)
            with open(self.profile_file, "w", encoding="utf-8") as f:
                json.dump(self._profiles, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"用户画像保存失败: {e}")

    def get_or_create(self, user_id: str = "default") -> dict:
        """获取或创建用户画像"""
        def _get():
            if user_id not in self._profiles:
                self._profiles[user_id] = {
                    "user_id": user_id,
                    "preferences": {
                        "domains": [],              # 偏好的学术领域
                        "keywords": [],             # 常用论文关键词
                        "language": "zh",           # 语言偏好
                    },
                    "reading_history": [],          # 最近阅读的论文 [{paper_id, title, read_at}]
                    "favorite_tools": [],           # 常用工具列表
                    "role": "researcher",           # 用户角色
                    "created_at": datetime.now().isoformat(),
                    "updated_at": datetime.now().isoformat(),
                }
                self._save()
                logger.info(f"创建新用户画像: {user_id}")
            return self._profiles[user_id]
        return self._with_lock(_get)

    def get_preferences(self, user_id: str = "default") -> dict:
        """获取用户偏好"""
        profile = self.get_or_create(user_id)
        return profile.get("preferences", {})

    def get_reading_history(self, user_id: str = "default", limit: int = 10) -> list[dict]:
        """获取最近阅读历史"""
        profile = self.get_or_create(user_id)
        history = profile.get("reading_history", [])
        return history[-limit:] if limit > 0 else history

    def update_field(self, user_id: str, field: str, value, sub_field: Optional[str] = None) -> None:
        """更新用户画像字段"""
        def _update():
            profile = self.get_or_create(user_id)
            if sub_field:
                if field not in profile:
                    profile[field] = {}
                profile[field][sub_field] = value
            else:
                profile[field] = value
            profile["updated_at"] = datetime.now().isoformat()
            self._save()
        self._with_lock(_update)

    def add_reading_record(self, user_id: str, paper_id: str, paper_title: str) -> None:
        """添加阅读记录（自动去重，保留最近 50 条）"""
        def _add():
            profile = self.get_or_create(user_id)
            history = profile.get("reading_history", [])

            # 去重：移除同 paper_id 的旧记录
            history = [r for r in history if r.get("paper_id") != paper_id]

            # 添加新记录
            history.append({
                "paper_id": paper_id,
                "title": paper_title,
                "read_at": datetime.now().isoformat(),
            })

            # 限制最多 50 条
            if len(history) > 50:
                history = history[-50:]

            profile["reading_history"] = history
            profile["updated_at"] = datetime.now().isoformat()
            self._save()
            logger.debug(f"阅读记录已添加: {user_id} → {paper_title[:50]}")
        self._with_lock(_add)

    def add_favorite_domain(self, user_id: str, domain: str) -> None:
        """添加偏好学术领域"""
        def _add():
            profile = self.get_or_create(user_id)
            domains = profile.get("preferences", {}).get("domains", [])
            if domain not in domains:
                domains.append(domain)
                profile["preferences"]["domains"] = domains
                profile["updated_at"] = datetime.now().isoformat()
                self._save()
        self._with_lock(_add)

    def add_keyword(self, user_id: str, keyword: str) -> None:
        """添加常用关键词"""
        def _add():
            profile = self.get_or_create(user_id)
            keywords = profile.get("preferences", {}).get("keywords", [])
            if keyword not in keywords:
                keywords.append(keyword)
                if len(keywords) > 100:
                    keywords = keywords[-100:]
                profile["preferences"]["keywords"] = keywords
                profile["updated_at"] = datetime.now().isoformat()
                self._save()
        self._with_lock(_add)

    def get_all_users(self) -> list[str]:
        """获取所有用户 ID"""
        return list(self._profiles.keys())


# 全局单例
user_profile = UserProfile()
