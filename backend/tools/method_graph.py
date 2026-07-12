"""
工具 ⑧: generate_method_graph — 生成方法关系图谱数据
"""
import logging

from backend.tools.base_tool import BaseTool
from backend.rag.rag_pipeline import rag_pipeline
from backend.domain.method_graph import method_graph

logger = logging.getLogger(__name__)


class MethodGraphTool(BaseTool):
    name = "generate_method_graph"
    description = "生成方法关系图谱：从论文中提取方法/模型名并构建关系有向图。参数: paper_id(论文ID)"
    requires_paper = True

    async def execute(self, **kwargs) -> dict:
        paper_id = kwargs.get("paper_id", None)

        try:
            # 检索论文全文
            results = await rag_pipeline.search(
                query="方法 模型 架构 算法",
                paper_id=paper_id,
                top_k=10,
            )

            if not results:
                return {
                    "success": True,
                    "result": "未找到论文内容，无法生成方法图谱。",
                    "error": None,
                }

            full_text = " ".join([r["content"] for r in results])
            graph_data = method_graph.build_graph(full_text)

            if not graph_data["nodes"]:
                return {
                    "success": True,
                    "result": "未在论文中检测到明确的方法/模型名称。",
                    "error": None,
                }

            import json
            return {
                "success": True,
                "result": json.dumps(graph_data, ensure_ascii=False),
                "graph_data": graph_data,
                "error": None,
            }

        except Exception as e:
            logger.error(f"generate_method_graph 失败: {e}")
            return {"success": False, "result": "", "error": str(e)}