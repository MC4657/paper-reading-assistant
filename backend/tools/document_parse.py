"""
工具 ⑥: document_parse — 文档解析入库
"""
import logging
import os
import uuid
from pathlib import Path

from backend.tools.base_tool import BaseTool
from backend.parser.document_parser import DocumentParser
from backend.rag.rag_pipeline import rag_pipeline
from config.settings import PAPERS_DIR

logger = logging.getLogger(__name__)


class DocumentParseTool(BaseTool):
    name = "document_parse"
    description = "解析上传的论文文档：解析 PDF/Word 并入库到 RAG 知识库。参数: file_path(文件路径)"
    requires_paper = False

    async def execute(self, **kwargs) -> dict:
        file_path = kwargs.get("file_path", "")

        if not file_path:
            return {"success": False, "result": "", "error": "文件路径不能为空"}

        # 验证文件
        error = DocumentParser.validate_file(file_path)
        if error:
            return {"success": False, "result": "", "error": error}

        try:
            # 解析文档
            parse_result = DocumentParser.parse(file_path)

            if not parse_result["success"]:
                return parse_result

            # 生成 paper_id
            paper_id = str(uuid.uuid4())[:8]
            title = parse_result["title"]
            full_text = parse_result["full_text"]
            pages = parse_result.get("pages", [])

            # 索引到 RAG
            pages_text = [p["text"] for p in pages] if pages else None
            index_result = await rag_pipeline.index_paper(
                paper_id=paper_id,
                title=title,
                full_text=full_text,
                pages_text=pages_text,
            )

            if not index_result["success"]:
                return index_result

            return {
                "success": True,
                "result": f"论文解析成功！\n"
                          f"- 标题: {title}\n"
                          f"- 页数: {parse_result.get('page_count', 0)}\n"
                          f"- 切片数: {index_result['chunk_count']}\n"
                          f"- Paper ID: {paper_id}\n"
                          f"- 扫描版: {'是' if parse_result.get('is_scanned') else '否'}",
                "paper_id": paper_id,
                "title": title,
                "page_count": parse_result.get("page_count", 0),
                "error": None,
            }

        except Exception as e:
            logger.error(f"document_parse 失败: {e}")
            return {"success": False, "result": "", "error": str(e)}