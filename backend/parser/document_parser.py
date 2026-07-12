"""
文档解析器 — PDF/Word 解析 + 文本清洗
"""
from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Optional

from config.settings import SUPPORTED_EXTENSIONS, MAX_FILE_SIZE_MB, PAPERS_DIR

logger = logging.getLogger(__name__)


class DocumentParser:
    """PDF/Word 文档解析器"""

    @staticmethod
    def validate_file(file_path: str) -> Optional[str]:
        """验证文件"""
        path = Path(file_path)
        if not path.exists():
            return f"文件不存在: {file_path}"

        ext = path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            return f"不支持的文件类型: {ext}，支持: {SUPPORTED_EXTENSIONS}"

        size_mb = path.stat().st_size / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            return f"文件过大: {size_mb:.1f}MB，限制: {MAX_FILE_SIZE_MB}MB"

        return None

    @staticmethod
    def parse_pdf(file_path: str) -> dict:
        """
        解析 PDF 文件

        Returns:
            {
                "success": bool,
                "title": str,
                "full_text": str,
                "pages": [{"page_num": int, "text": str}, ...],
                "page_count": int,
                "is_scanned": bool,
                "error": str | None,
            }
        """
        try:
            import fitz  # PyMuPDF

            doc = fitz.open(file_path)
            page_count = len(doc)

            # 提取标题（从第一页或元数据）
            title = doc.metadata.get("title", "")
            if not title:
                first_page = doc[0].get_text()
                lines = first_page.strip().split("\n")
                title = lines[0].strip() if lines else "未知标题"

            pages = []
            full_text_parts = []
            is_scanned = True

            for i, page in enumerate(doc):
                text = page.get_text()
                if text.strip():
                    is_scanned = False  # 有文本内容，非扫描版
                full_text_parts.append(text)
                pages.append({"page_num": i + 1, "text": text})

            doc.close()

            full_text = "\n\n".join(full_text_parts)

            return {
                "success": True,
                "title": title,
                "full_text": full_text,
                "pages": pages,
                "page_count": page_count,
                "is_scanned": is_scanned and page_count > 0,
                "error": None,
            }

        except Exception as e:
            logger.error(f"PDF 解析失败: {e}")
            return {
                "success": False,
                "title": "",
                "full_text": "",
                "pages": [],
                "page_count": 0,
                "is_scanned": False,
                "error": str(e),
            }

    @staticmethod
    def parse_docx(file_path: str) -> dict:
        """
        解析 Word 文档

        Returns:
            {
                "success": bool,
                "title": str,
                "full_text": str,
                "error": str | None,
            }
        """
        try:
            from docx import Document

            doc = Document(file_path)

            # 提取标题
            title = ""
            for para in doc.paragraphs:
                if para.style.name.startswith("Heading") or para.style.name == "Title":
                    title = para.text.strip()
                    break
            if not title:
                title = Path(file_path).stem

            paragraphs = []
            for para in doc.paragraphs:
                if para.text.strip():
                    paragraphs.append(para.text)

            full_text = "\n\n".join(paragraphs)

            return {
                "success": True,
                "title": title,
                "full_text": full_text,
                "error": None,
            }

        except Exception as e:
            logger.error(f"Word 解析失败: {e}")
            return {
                "success": False,
                "title": "",
                "full_text": "",
                "error": str(e),
            }

    @staticmethod
    def parse(file_path: str) -> dict:
        """统一解析入口"""
        path = Path(file_path)
        ext = path.suffix.lower()

        if ext == ".pdf":
            return DocumentParser.parse_pdf(file_path)
        elif ext in (".docx", ".doc"):
            return DocumentParser.parse_docx(file_path)
        else:
            return {
                "success": False,
                "title": "",
                "full_text": "",
                "error": f"不支持的文件类型: {ext}",
            }

    @staticmethod
    def clean_text(text: str) -> str:
        """清洗文本"""
        # 移除多余空白
        text = re.sub(r"\s+", " ", text)
        # 移除控制字符
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
        return text.strip()