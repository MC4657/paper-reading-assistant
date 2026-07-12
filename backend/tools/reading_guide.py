"""
工具 ⑨: generate_reading_guide — 生成阅读向导
"""
import logging

from backend.tools.base_tool import BaseTool
from backend.rag.rag_pipeline import rag_pipeline
from backend.domain.reading_guide import reading_guide

logger = logging.getLogger(__name__)


class ReadingGuideTool(BaseTool):
    name = "generate_reading_guide"
    description = "生成阅读向导：提取论文章节结构并预估阅读时间。参数: paper_id(论文ID)"
    requires_paper = True

    async def execute(self, **kwargs) -> dict:
        paper_id = kwargs.get("paper_id", None)

        try:
            # 检索论文全文
            results = await rag_pipeline.search(
                query="abstract introduction method experiment conclusion",
                paper_id=paper_id,
                top_k=10,
            )

            if not results:
                return {
                    "success": True,
                    "result": "未找到论文内容，无法生成阅读向导。",
                    "error": None,
                }

            full_text = " ".join([r["content"] for r in results])
            meta = results[0].get("metadata", {}) if results else {}
            title = meta.get("title", "未知论文")

            guide = reading_guide.generate_guide(full_text, title)

            # 格式化输出
            sections_text = "\n".join(
                f"{'  ' * (s['level'] - 1)}- {s['title']}"
                for s in guide["sections"][:15]
            )

            output = (
                f"## 阅读向导: {title}\n\n"
                f"**预估阅读时间**: {guide['reading_time']['total_minutes']} 分钟\n"
                f"**中文字数**: {guide['reading_time']['cn_chars']}\n"
                f"**英文单词数**: {guide['reading_time']['en_words']}\n\n"
                f"### 章节结构\n{sections_text}"
            )

            return {
                "success": True,
                "result": output,
                "guide": guide,
                "error": None,
            }

        except Exception as e:
            logger.error(f"generate_reading_guide 失败: {e}")
            return {"success": False, "result": "", "error": str(e)}