"""
工具 ③: paper_compare — 跨论文对比分析
"""
import logging

from backend.tools.base_tool import BaseTool
from backend.rag.rag_pipeline import rag_pipeline
from backend.rag.vector_store import vector_store

logger = logging.getLogger(__name__)


class PaperCompareTool(BaseTool):
    name = "paper_compare"
    description = "跨论文对比分析：对比多篇论文的方法、结果等。参数: aspect(对比维度，如 method/result), paper_ids(论文ID列表)"
    requires_paper = True

    async def execute(self, **kwargs) -> dict:
        aspect = kwargs.get("aspect", "method")
        paper_ids = kwargs.get("paper_ids", [])

        if not paper_ids:
            # 获取所有论文
            all_papers = vector_store.get_all_papers()
            paper_ids = [p["paper_id"] for p in all_papers]

        if len(paper_ids) < 2:
            return {
                "success": False,
                "result": "",
                "error": "需要至少2篇论文进行对比",
            }

        try:
            aspect_queries = {
                "method": "提出的方法 模型架构",
                "result": "实验结果 性能指标",
                "innovation": "创新点 贡献",
                "limitation": "局限性 不足",
            }
            query = aspect_queries.get(aspect, aspect_queries["method"])

            comparisons = []
            for pid in paper_ids[:5]:  # 最多对比5篇
                results = await rag_pipeline.search(query=query, paper_id=pid, top_k=2)
                if results:
                    content = " ".join([r["content"][:300] for r in results])
                    comparisons.append({
                        "paper_id": pid,
                        "content": content,
                    })

            if not comparisons:
                return {
                    "success": True,
                    "result": "未找到对比内容。",
                    "error": None,
                }

            formatted = []
            for i, comp in enumerate(comparisons, 1):
                formatted.append(f"## 论文 {i}\n{comp['content']}")

            return {
                "success": True,
                "result": "\n\n---\n\n".join(formatted),
                "error": None,
            }

        except Exception as e:
            logger.error(f"paper_compare 失败: {e}")
            return {"success": False, "result": "", "error": str(e)}