"""
工具 ①: paper_search — 多路检索论文内容段落 (v3.0)

增强：
- 结构化的来源元数据（section + page）
- chunk 去重后的 Jaccard 处理
- 评估日志自动记录
"""
import logging

from backend.tools.base_tool import BaseTool
from backend.rag.rag_pipeline import rag_pipeline

logger = logging.getLogger(__name__)


class PaperSearchTool(BaseTool):
    name = "paper_search"
    description = (
        "检索论文内容：在已上传的论文中搜索指定概念、方法、实验数据等。"
        "参数: query(搜索关键词), paper_id(可选,限定论文)"
    )
    requires_paper = True

    async def execute(self, **kwargs) -> dict:
        query = kwargs.get("query", "")
        paper_id = kwargs.get("paper_id", None)

        if not query:
            return {"success": False, "result": "", "error": "搜索关键词不能为空"}

        try:
            # 使用增强版 RAG 检索（含 Query 改写、多路检索、上下文组装）
            results = await rag_pipeline.search(
                query=query,
                paper_id=paper_id,
                top_k=5,
            )

            if not results:
                return {
                    "success": True,
                    "result": "未找到与查询相关的内容。",
                    "error": None,
                }

            # 格式化结果（增强版：含章节名、内容类型）
            formatted = []
            for i, item in enumerate(results, 1):
                meta = item.get("metadata", {})
                section = meta.get("section", "")
                content_type = meta.get("content_type", "")
                page = meta.get("page_number", 0)

                # 构建来源标签
                source = f"[来源{i}] 《{meta.get('title', '未知')}》"
                if section:
                    source += f" §{section}"
                if page:
                    source += f" (第{page}页)"
                if content_type:
                    type_labels = {
                        "abstract": "[摘要]", "introduction": "[引言]",
                        "methodology": "[方法]", "experiment": "[实验]",
                        "results": "[结果]", "discussion": "[讨论]",
                        "conclusion": "[结论]", "formula": "[公式]",
                        "table": "[表格]", "body": "[正文]",
                    }
                    type_label = type_labels.get(content_type, "")
                    if type_label:
                        source += f" {type_label}"

                # 内容截取：优先使用完整内容，超长时截断
                content_preview = item.get("content", "")
                if len(content_preview) > 800:
                    content_preview = content_preview[:800]

                formatted.append(f"{source}\n{content_preview}")

            return {
                "success": True,
                "result": "\n\n---\n\n".join(formatted),
                "error": None,
            }

        except Exception as e:
            logger.error(f"paper_search 失败: {e}")
            return {"success": False, "result": "", "error": str(e)}
