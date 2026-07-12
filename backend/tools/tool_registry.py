"""
工具注册中心 — 管理所有工具，提供安全调度
"""
import logging
from typing import Optional

from backend.tools.base_tool import BaseTool
from config.roles import Role, ROLE_TOOL_PERMISSIONS

logger = logging.getLogger(__name__)


class ToolRegistry:
    """工具注册与调度中心"""

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """注册工具"""
        self._tools[tool.name] = tool
        logger.info(f"工具已注册: {tool.name}")

    def get_tool(self, name: str) -> Optional[BaseTool]:
        """获取工具"""
        return self._tools.get(name)

    def list_tools(self) -> list[dict]:
        """列出所有工具信息"""
        return [tool.to_dict() for tool in self._tools.values()]

    def get_tool_names(self) -> list[str]:
        """获取所有工具名"""
        return list(self._tools.keys())

    def get_tool_descriptions(self) -> str:
        """获取格式化的工具描述（用于 Prompt）"""
        lines = []
        for tool in self._tools.values():
            lines.append(f"- **{tool.name}**: {tool.description}")
        return "\n".join(lines)

    def check_permission(self, tool_name: str, role: Role) -> bool:
        """检查角色是否有权限使用工具"""
        if tool_name not in self._tools:
            return False
        if role == Role.ADMIN:
            return True
        return tool_name in ROLE_TOOL_PERMISSIONS.get(role, set())

    async def execute(
        self,
        tool_name: str,
        role: Role = Role.USER,
        **kwargs,
    ) -> dict:
        """
        安全执行工具

        Args:
            tool_name: 工具名
            role: 用户角色
            **kwargs: 工具参数

        Returns:
            {"success": bool, "result": str, "error": str | None}
        """
        # 权限检查
        if not self.check_permission(tool_name, role):
            return {
                "success": False,
                "result": "",
                "error": f"权限不足：角色 {role.value} 不能使用工具 {tool_name}",
            }

        tool = self.get_tool(tool_name)
        if tool is None:
            return {
                "success": False,
                "result": "",
                "error": f"工具不存在: {tool_name}",
            }

        try:
            logger.info(f"执行工具: {tool_name}, 参数: {kwargs}")
            result = await tool.execute(**kwargs)
            return result
        except Exception as e:
            logger.error(f"工具执行失败 [{tool_name}]: {e}")
            return {
                "success": False,
                "result": "",
                "error": str(e),
            }


# 全局单例
tool_registry = ToolRegistry()