"""
阅读向导 — 章节列表 + 预估阅读时间 + 进度条
"""
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# 阅读速度估算
CN_CHARS_PER_MINUTE = 300  # 中文 ~300字/分钟
EN_WORDS_PER_MINUTE = 250  # 英文 ~250词/分钟


class ReadingGuide:
    """阅读向导生成器"""

    @staticmethod
    def extract_sections(text: str) -> list[dict]:
        """
        提取章节结构（H1-H4 标题层级）

        Returns:
            [{"level": int, "title": str, "start": int, "word_count": int}, ...]
        """
        # 匹配常见章节标题模式
        section_patterns = [
            # 编号模式: 1. Introduction, 2.1 Method
            (r"^(#{1,4})\s+(.+)$", lambda m: (len(m.group(1)), m.group(2).strip())),
            # 中文编号: 一、引言, 二、方法
            (r"^([一二三四五六七八九十]+)[、，]\s*(.+)$", lambda m: (1, m.group(0).strip())),
            # 数字编号: 1 Introduction, 2.1 Method
            (r"^(\d+(?:\.\d+)*)\s+([A-Z][A-Za-z\s]+)$", lambda m: (1, m.group(0).strip())),
            # 关键词: Abstract, Introduction, Method, Experiment, Conclusion
            (r"^(Abstract|Introduction|Related Work|Method|Experiment|Results?|Conclusion|Discussion|References?)\b",
             lambda m: (1, m.group(1).strip())),
        ]

        sections = []
        lines = text.split("\n")

        for i, line in enumerate(lines):
            line = line.strip()
            if not line or len(line) > 100:
                continue

            for pattern, extractor in section_patterns:
                m = re.match(pattern, line, re.IGNORECASE)
                if m:
                    level, title = extractor(m)
                    # 计算该节字数（粗略估计到下一个节标题）
                    word_count = ReadingGuide._count_words(line)
                    sections.append({
                        "level": min(level, 4),
                        "title": title,
                        "start": i,
                        "word_count": word_count,
                    })
                    break

        return sections

    @staticmethod
    def _count_words(text: str) -> int:
        """估算字数"""
        cn_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
        en_words = len(re.findall(r"[a-zA-Z]+", text))
        return cn_chars + en_words

    @staticmethod
    def estimate_reading_time(text: str) -> dict:
        """
        预估阅读时间

        Returns:
            {"total_minutes": int, "cn_chars": int, "en_words": int}
        """
        cn_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
        en_words = len(re.findall(r"[a-zA-Z]+", text))

        cn_minutes = cn_chars / CN_CHARS_PER_MINUTE
        en_minutes = en_words / EN_WORDS_PER_MINUTE

        total_minutes = cn_minutes + en_minutes

        # 公式翻倍估计
        formula_count = len(re.findall(r"\$[^$]+\$|\\begin\{equation\}", text))
        total_minutes += formula_count * 0.5  # 每个公式约30秒

        return {
            "total_minutes": round(max(1, total_minutes)),
            "cn_chars": cn_chars,
            "en_words": en_words,
        }

    @staticmethod
    def generate_guide(text: str, title: str = "") -> dict:
        """
        生成完整阅读向导

        Returns:
            {
                "title": str,
                "sections": list[dict],
                "reading_time": dict,
                "total_pages": int,
            }
        """
        sections = ReadingGuide.extract_sections(text)
        reading_time = ReadingGuide.estimate_reading_time(text)

        return {
            "title": title,
            "sections": sections,
            "reading_time": reading_time,
            "total_pages": len(sections),
        }


# 全局单例
reading_guide = ReadingGuide()