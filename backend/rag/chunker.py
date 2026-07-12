"""
语义感知动态分块器 — Chunking 2.0

改进项：
- 章节识别：正则匹配中英文章节标题模式
- 内容类型标记：基于标题关键词映射到 abstract/introduction/methodology/experiment/conclusion
- 句子边界重叠：反向查找前一个 chunk 的最后一个完整句子边界
- 公式/表格独立：识别 $...$ / $$...$$ 和表格行，保持完整不切割
- Parent Chunk 引用：支持 Small-to-Big Retrieval
"""
from __future__ import annotations

import re
import logging
import uuid
import hashlib
from typing import Optional

from config.settings import (
    CHUNK_SIZE, CHUNK_OVERLAP, CHUNK_MIN_SIZE, CHUNK_MAX_SIZE,
    CHUNK_OVERLAP_SENTENCE, CONTENT_TYPE_MAPPING,
)

logger = logging.getLogger(__name__)

# 中英文章节标题正则模式
SECTION_PATTERNS = re.compile(
    r"(?:"
    # 中文：第X章、第一章、一、第二章
    r"第[一二三四五六七八九十\d]+章[\s\S]{0,30}"
    r"|"
    # 英文：1. / 1.1 / 1.1.1 / I. / A. Introduction
    r"(?:[1-9]\d*\.)+(?:\s+\S+){1,20}"
    r"|"
    # Abstract / Introduction / Method / Experiment / Conclusion 等独立标题
    r"^(?:Abstract|Introduction|Related\s+Work|Method|Experiment|Results?|Discussion|Conclusion|References?)\b"
    r"|"
    # 中文独立标题
    r"^(?:摘要|引言|绪论|介绍|相关工作|方法|方法论|实验|结果|讨论|结论|参考文献?)"
    r")",
    re.IGNORECASE | re.MULTILINE,
)

# 公式检测正则
FORMULA_PATTERN = re.compile(r"(\${1,2}[^$]+\${1,2})")

# 表格行检测正则
TABLE_ROW_PATTERN = re.compile(r"\|.+\|")


class Chunker:
    """语义感知文档切片器 (Chunking 2.0)"""

    def __init__(
        self,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP,
        min_size: int = CHUNK_MIN_SIZE,
        max_size: int = CHUNK_MAX_SIZE,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_size = min_size
        self.max_size = max_size
        self._chunk_counter = 0

    def chunk_text(
        self,
        text: str,
        paper_id: str,
        title: str = "未知",
        page_number: Optional[int] = None,
    ) -> list[dict]:
        """
        将文本切分为结构感知的块

        Args:
            text: 原始文本
            paper_id: 论文 ID
            title: 论文标题
            page_number: 页码

        Returns:
            [{"id": str, "content": str, "metadata": dict}, ...]
        """
        if not text or not text.strip():
            return []

        # 步骤 1: 章节检测
        sections = self._detect_sections(text)

        # 步骤 2: 对每个 section 进行段落分组和分块
        all_chunks = []
        prev_chunk_id = None

        for section_info in sections:
            section_chunks = self._chunk_section(
                section_info, paper_id, title, page_number, prev_chunk_id
            )
            if section_chunks:
                prev_chunk_id = section_chunks[-1]["id"]
                # 建立 prev/next chunk 关联
                for i, chunk in enumerate(section_chunks):
                    if i > 0:
                        chunk["metadata"]["prev_chunk_id"] = section_chunks[i - 1]["id"]
                    if i < len(section_chunks) - 1:
                        chunk["metadata"]["next_chunk_id"] = section_chunks[i + 1]["id"]
                all_chunks.extend(section_chunks)

        # 步骤 3: 合并过小的 chunk
        all_chunks = self._merge_small_chunks(all_chunks)

        logger.info(
            f"分块完成: paper={paper_id}, pages={page_number}, "
            f"sections={len(sections)}, chunks={len(all_chunks)}"
        )
        return all_chunks

    def _detect_sections(self, text: str) -> list[dict]:
        """
        检测文中的章节边界

        Returns:
            [{"title": str, "content": str, "content_type": str}, ...]
        """
        matches = list(SECTION_PATTERNS.finditer(text))

        if not matches:
            # 无章节：整文作为一个 section
            return [{"title": "", "content": text, "content_type": "unknown"}]

        sections = []

        # 第一个 match 之前的内容（摘要等）
        if matches[0].start() > 0:
            prefix = text[:matches[0].start()].strip()
            if prefix:
                sections.append({
                    "title": text[:min(100, len(text))].split("\n")[0] if not matches else "",
                    "content": prefix,
                    "content_type": self._map_content_type(prefix[:200]),
                })

        # 每个匹配的 section
        for i, match in enumerate(matches):
            section_title = match.group().strip()
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            content = text[start:end].strip()

            # 去除 section title 本身，保留内容
            if content.startswith(section_title):
                content = content[len(section_title):].strip()

            if content:
                sections.append({
                    "title": section_title,
                    "content": content,
                    "content_type": self._map_content_type(section_title),
                })

        return sections

    def _map_content_type(self, text: str) -> str:
        """根据文本内容映射到内容类型"""
        text_lower = text.lower()
        for keyword, ctype in CONTENT_TYPE_MAPPING.items():
            if keyword in text_lower:
                return ctype
        return "body"

    def _chunk_section(
        self,
        section_info: dict,
        paper_id: str,
        title: str,
        page_number: Optional[int],
        prev_chunk_id: Optional[str],
    ) -> list[dict]:
        """对单个 section 进行分段分块"""
        section_title = section_info["title"]
        content = section_info["content"]
        content_type = section_info["content_type"]

        # 按段落分割
        paragraphs = self._split_by_paragraphs(content)

        chunks = []
        current_chunk = ""
        current_section_id = f"{paper_id}_sec_{hashlib.md5(section_title.encode()).hexdigest()[:8]}"

        for para in paragraphs:
            if not para.strip():
                continue

            # 检测公式 / 表格 — 独立成 chunk
            if FORMULA_PATTERN.search(para) or TABLE_ROW_PATTERN.match(para.strip()):
                # 先保存当前积累的 chunk
                if current_chunk.strip():
                    chunk = self._create_chunk(
                        current_chunk.strip(), paper_id, title, page_number,
                        section_title, content_type, current_section_id,
                    )
                    chunks.append(chunk)
                    current_chunk = ""

                # 公式/表格独立 chunk
                formula_chunk = self._create_chunk(
                    para.strip(), paper_id, title, page_number,
                    section_title, "formula" if FORMULA_PATTERN.search(para) else "table",
                    current_section_id,
                )
                chunks.append(formula_chunk)
                continue

            # 检查是否需要分块
            if len(current_chunk) + len(para) > self.chunk_size and current_chunk:
                chunk = self._create_chunk(
                    current_chunk.strip(), paper_id, title, page_number,
                    section_title, content_type, current_section_id,
                )
                chunks.append(chunk)

                # 句子边界感知重叠
                if CHUNK_OVERLAP_SENTENCE and self.chunk_overlap > 0:
                    overlap_text = self._get_sentence_boundary_overlap(current_chunk)
                else:
                    overlap_text = current_chunk[-self.chunk_overlap:] if self.chunk_overlap > 0 else ""

                current_chunk = overlap_text + para
            else:
                current_chunk += para + "\n"

            # 如果当前 chunk 超过最大限制，强制分割
            while len(current_chunk) > self.max_size and self.max_size > 0:
                split_point = self._find_best_split_point(current_chunk)
                chunk = self._create_chunk(
                    current_chunk[:split_point].strip(), paper_id, title, page_number,
                    section_title, content_type, current_section_id,
                )
                chunks.append(chunk)

                if CHUNK_OVERLAP_SENTENCE and self.chunk_overlap > 0:
                    overlap_text = self._get_sentence_boundary_overlap(current_chunk[:split_point])
                else:
                    overlap_text = current_chunk[max(0, split_point - self.chunk_overlap):split_point]

                current_chunk = overlap_text + current_chunk[split_point:]

        # 保存最后一个 chunk
        if current_chunk.strip():
            chunk = self._create_chunk(
                current_chunk.strip(), paper_id, title, page_number,
                section_title, content_type, current_section_id,
            )
            chunks.append(chunk)

        return chunks

    def _get_sentence_boundary_overlap(self, text: str) -> str:
        """从文本末尾反向查找最后一个完整句子的边界作为重叠起点"""
        # 查找最后一个句子结束位置
        for match in re.finditer(r"[。！？.!?\n]", text):
            last_boundary = match.start()
        else:
            # 没有找到句末标点，取字符级 overlap
            if not text:
                return ""
            return text[-self.chunk_overlap:]

        # 从句末标点后一个字符开始取 overlapping 内容
        start = max(0, last_boundary + 1 - self.chunk_overlap)
        return text[start:]

    def _find_best_split_point(self, text: str) -> int:
        """找到最佳的切分点（句子边界）"""
        # 在 chunk_size 范围内找最后一个句子边界
        target = self.chunk_size
        best = target
        for match in re.finditer(r"[。！？.!?]\s*", text):
            pos = match.end()
            if pos <= target:
                best = pos
            elif pos <= self.max_size:
                best = pos
                break
        return best if best > 0 else target

    def _split_by_paragraphs(self, text: str) -> list[str]:
        """按段落分割文本，对长段落进一步按句子分割"""
        paragraphs = re.split(r"\n\s*\n", text)
        result = []
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            if len(para) > self.max_size * 2:
                # 长段落按句子分割
                sentences = re.split(r"(?<=[。！？.!?])\s*", para)
                result.extend([s.strip() for s in sentences if s.strip()])
            else:
                result.append(para)
        return result

    def _merge_small_chunks(self, chunks: list[dict]) -> list[dict]:
        """合并过小的 chunk（< min_size）到相邻 chunk"""
        if not chunks or len(chunks) <= 1:
            return chunks

        merged = []
        pending = None  # 等待合并的小 chunk

        for chunk in chunks:
            content_len = len(chunk["content"])
            if content_len < self.min_size:
                # 小 chunk — 尝试合并到 pending
                if pending is not None:
                    # 合并两个小 chunk
                    combined = pending["content"] + "\n" + chunk["content"]
                    chunk_id = f"{chunk['metadata']['paper_id']}_chunk_{hashlib.md5(combined.encode()).hexdigest()[:8]}"
                    merged.append({
                        "id": chunk_id,
                        "content": combined,
                        "metadata": {
                            **pending["metadata"],
                            "chunk_size": len(combined),
                            "merged": True,
                        },
                    })
                    pending = None
                else:
                    pending = chunk
            else:
                if pending is not None:
                    # 将 pending 合并到当前 chunk 的开头
                    combined = pending["content"] + "\n" + chunk["content"]
                    chunk_id = f"{chunk['metadata']['paper_id']}_chunk_{hashlib.md5(combined.encode()).hexdigest()[:8]}"
                    merged.append({
                        "id": chunk_id,
                        "content": combined,
                        "metadata": {
                            **chunk["metadata"],
                            "chunk_size": len(combined),
                            "merged": True,
                        },
                    })
                    pending = None
                else:
                    merged.append(chunk)

        # 处理最后的 pending
        if pending is not None and merged:
            # 合并到最后一个 chunk
            last = merged[-1]
            combined = last["content"] + "\n" + pending["content"]
            chunk_id = f"{last['metadata']['paper_id']}_chunk_{hashlib.md5(combined.encode()).hexdigest()[:8]}"
            merged[-1] = {
                "id": chunk_id,
                "content": combined,
                "metadata": {
                    **last["metadata"],
                    "chunk_size": len(combined),
                    "merged": True,
                },
            }
        elif pending is not None:
            merged.append(pending)

        return merged

    def _create_chunk(
        self,
        content: str,
        paper_id: str,
        title: str,
        page_number: Optional[int],
        section_title: str,
        content_type: str,
        section_id: str,
    ) -> dict:
        """创建带丰富元数据的块数据结构"""
        chunk_id = f"{paper_id}_chunk_{hashlib.md5(content.encode()).hexdigest()[:8]}"
        return {
            "id": chunk_id,
            "content": content,
            "metadata": {
                "paper_id": paper_id,
                "title": title,
                "page_number": page_number or 0,
                "chunk_size": len(content),
                "section": section_title,
                "content_type": content_type,
                "section_id": section_id,
                "prev_chunk_id": "",
                "next_chunk_id": "",
            },
        }
