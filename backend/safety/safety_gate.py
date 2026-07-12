"""
安全网关 — 白名单 + 注入检测 + 输出过滤
"""
import re
import logging
from typing import Optional, Tuple

from config.settings import INJECTION_PATTERNS, MAX_INPUT_LENGTH, ALLOWED_FILE_EXTENSIONS
from config.roles import Role

logger = logging.getLogger(__name__)


class SafetyGate:
    """安全网关"""

    @staticmethod
    def sanitize_input(user_input: str) -> Tuple[str, Optional[str]]:
        """
        输入清洗和注入检测

        Returns:
            (sanitized_input, error_message)
        """
        if not user_input or not user_input.strip():
            return "", "输入不能为空"

        # 长度检查
        if len(user_input) > MAX_INPUT_LENGTH:
            return user_input[:MAX_INPUT_LENGTH], None

        # 注入检测
        input_lower = user_input.lower()
        for pattern in INJECTION_PATTERNS:
            if pattern.lower() in input_lower:
                logger.warning(f"检测到注入攻击: {pattern}")
                return "", f"输入包含不安全内容，已被拦截"

        # 清理特殊标记
        sanitized = user_input
        sanitized = re.sub(r"<\|[^|]+\|>", "", sanitized)  # 移除 <|im_start|> 等
        sanitized = sanitized.strip()

        return sanitized, None

    @staticmethod
    def check_file_extension(filename: str) -> Tuple[bool, str]:
        """检查文件扩展名"""
        import os
        ext = os.path.splitext(filename)[1].lower()
        if ext not in ALLOWED_FILE_EXTENSIONS:
            return False, f"不支持的文件类型: {ext}"
        return True, ""

    @staticmethod
    def check_output(output: str) -> str:
        """输出过滤"""
        # 移除可能的敏感信息
        output = re.sub(r"sk-[a-zA-Z0-9]{20,}", "[API_KEY]", output)
        return output

    @staticmethod
    def check_permission(tool_name: str, role: Role) -> Tuple[bool, str]:
        """检查权限"""
        from config.roles import ROLE_TOOL_PERMISSIONS

        if role == Role.ADMIN:
            return True, ""

        allowed = ROLE_TOOL_PERMISSIONS.get(role, set())
        if tool_name not in allowed:
            return False, f"权限不足：角色 {role.value} 不能使用工具 {tool_name}"

        return True, ""


# 全局单例
safety_gate = SafetyGate()