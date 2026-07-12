"""
工具 ⑤: citation_export — 引用格式导出（BibTeX/GB7714）
"""
import logging
from datetime import datetime

from backend.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)


class CitationExportTool(BaseTool):
    name = "citation_export"
    description = "导出引用格式：生成 BibTeX 或 GB7714 格式的论文引用。参数: title(论文标题), authors(作者,逗号分隔), year(年份), journal(期刊/会议), format(bibtex/gb7714)"
    requires_paper = False

    async def execute(self, **kwargs) -> dict:
        title = kwargs.get("title", "Unknown Title")
        authors = kwargs.get("authors", "Unknown Authors")
        year = kwargs.get("year", str(datetime.now().year))
        journal = kwargs.get("journal", "arXiv preprint")
        fmt = kwargs.get("format", "bibtex")

        try:
            # 生成 BibTeX key
            first_author = authors.split(",")[0].strip().split()[-1] if authors else "Unknown"
            bib_key = f"{first_author}{year}"

            author_list = " and ".join(a.strip() for a in authors.split(","))

            if fmt == "bibtex":
                citation = f"""@article{{{bib_key},
  title   = {{{title}}},
  author  = {{{author_list}}},
  year    = {{{year}}},
  journal = {{{journal}}}
}}"""
            else:  # GB7714
                citation = f"{authors}. {title}[J]. {journal}, {year}."

            return {
                "success": True,
                "result": citation,
                "error": None,
            }

        except Exception as e:
            logger.error(f"citation_export 失败: {e}")
            return {"success": False, "result": "", "error": str(e)}