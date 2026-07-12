"""
工具基类 — 定义统一接口
"""
from abc import ABC, abstractmethod
from typing import Any


class BaseTool(ABC):
    """所有工具的基类"""

    name: str = ""
    description: str = ""
    requires_paper: bool = False  # 是否需要论文上下文

    @abstractmethod
    async def execute(self, **kwargs) -> dict[str, Any]:
        """
        执行工具

        Returns:
            {"success": bool, "result": str, "error": str | None}
        """
        ...

    def to_dict(self) -> dict:
        """工具信息序列化"""
        return {
            "name": self.name,
            "description": self.description,
            "requires_paper": self.requires_paper,
        }