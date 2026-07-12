"""
工具 ②: paper_summarize — 四段式总结（问题/方法/贡献/结果）
"""
import logging

from backend.tools.base_tool import BaseTool
from backend.rag.rag_pipeline import rag_pipeline

logger = logging.getLogger(__name__)


class PaperSummarizeTool(BaseTool):
    name = "paper_summarize"
    description = "结构化总结论文：提供四段式总结（问题/方法/贡献/结果）。参数: paper_id(可选,论文ID)"
    requires_paper = True

    async def execute(self, **kwargs) -> dict:
        paper_id = kwargs.get("paper_id", None)

        try:
            # 检索论文的关键段落
            queries = [
                ("问题背景", "本文研究的问题 背景 动机"),
                ("方法", "本文提出的方法 模型 算法"),
                ("贡献创新", "本文的贡献 创新点"),
                ("实验结果", "实验 结果 性能"),
            ]

            sections = []
            for section_name, query in queries:
                results = await rag_pipeline.search(
                    query=query,
                    paper_id=paper_id,
                    top_k=2,
                )
                if results:
                    content = " ".join([r["content"][:300] for r in results])
                    sections.append(f"## {section_name}\n{content}")

            if not sections:
                return {
                    "success": True,
                    "result": "未找到足够的论文内容来生成总结。请确保论文已上传并解析。",
                    "error": None,
                }

            summary = "\n\n".join(sections)
            return {
                "success": True,
                "result": summary,
                "error": None,
            }

        except Exception as e:
            logger.error(f"paper_summarize 失败: {e}")
            return {"success": False, "result": "", "error": str(e)}