"""
工具 ④: term_explain — 学术术语解释
"""
import logging

from backend.tools.base_tool import BaseTool
from backend.domain.term_db import term_db

logger = logging.getLogger(__name__)


class TermExplainTool(BaseTool):
    name = "term_explain"
    description = "解释学术术语：从内置术语库中查找术语定义。参数: term(术语名)"
    requires_paper = False

    async def execute(self, **kwargs) -> dict:
        term = kwargs.get("term", "")

        if not term:
            return {"success": False, "result": "", "error": "术语名不能为空"}

        try:
            result = term_db.search(term)

            if not result:
                return {
                    "success": True,
                    "result": f"未找到术语「{term}」的解释，请尝试其他关键词。",
                    "error": None,
                }

            return {
                "success": True,
                "result": result,
                "error": None,
            }

        except Exception as e:
            logger.error(f"term_explain 失败: {e}")
            return {"success": False, "result": "", "error": str(e)}