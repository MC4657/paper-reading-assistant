"""
工具 ⑩: explain_term_context — 上下文术语解释（合并到 term_explain 增强版）
"""
import logging

from backend.tools.base_tool import BaseTool
from backend.domain.term_db import term_db
from backend.rag.rag_pipeline import rag_pipeline

logger = logging.getLogger(__name__)


class ExplainTermContextTool(BaseTool):
    name = "explain_term_context"
    description = "上下文术语解释：结合论文上下文解释学术术语。参数: term(术语名), paper_id(可选,论文ID)"
    requires_paper = False

    async def execute(self, **kwargs) -> dict:
        term = kwargs.get("term", "")
        paper_id = kwargs.get("paper_id", None)

        if not term:
            return {"success": False, "result": "", "error": "术语名不能为空"}

        try:
            # 先从术语库查找
            term_result = term_db.search(term)

            # 如果有论文上下文，检索相关段落
            context = ""
            if paper_id:
                results = await rag_pipeline.search(
                    query=term,
                    paper_id=paper_id,
                    top_k=2,
                )
                if results:
                    context = "\n\n### 论文上下文\n" + "\n".join(
                        r["content"][:300] for r in results
                    )

            if term_result:
                return {
                    "success": True,
                    "result": term_result + context,
                    "error": None,
                }

            if context:
                return {
                    "success": True,
                    "result": f"术语库中未找到「{term}」的定义，但论文中有相关上下文：\n{context}",
                    "error": None,
                }

            return {
                "success": True,
                "result": f"未找到术语「{term}」的解释，请尝试其他关键词。",
                "error": None,
            }

        except Exception as e:
            logger.error(f"explain_term_context 失败: {e}")
            return {"success": False, "result": "", "error": str(e)}