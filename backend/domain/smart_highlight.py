"""
智能高亮 — 四色标注：方法/模型(蓝)、公式/定理(黄)、实验数据(红)、重要结论(绿)
"""
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# 高亮规则
HIGHLIGHT_RULES = {
    "method": {
        "color": "blue",
        "label": "方法/模型",
        "keywords": ["propose", "proposed", "method", "model", "approach", "framework",
                     "提出", "本文提出", "方法", "模型", "我们提出", "我们设计"],
    },
    "formula": {
        "color": "yellow",
        "label": "公式/定理",
        "keywords": ["theorem", "lemma", "equation", "formula", "定理", "引理", "公式",
                     "证明", "推导"],
    },
    "experiment": {
        "color": "red",
        "label": "实验数据",
        "keywords": ["experiment", "result", "table", "accuracy", "performance",
                     "实验", "结果", "表", "准确率", "性能", "数据集", "dataset"],
    },
    "conclusion": {
        "color": "green",
        "label": "重要结论",
        "keywords": ["contribution", "conclusion", "finding", "本文贡献", "结论",
                     "总结", "发现", "贡献", "本文", "我们"],
    },
}


class SmartHighlight:
    """智能高亮标注器"""

    @staticmethod
    def analyze_page(text: str) -> list[dict]:
        """
        分析页面文本，返回高亮标注列表

        Returns:
            [{"start": int, "end": int, "color": str, "label": str, "text": str}, ...]
        """
        highlights = []

        for category, rule in HIGHLIGHT_RULES.items():
            for keyword in rule["keywords"]:
                # 查找关键词位置
                for match in re.finditer(re.escape(keyword), text, re.IGNORECASE):
                    # 扩展上下文（取关键词所在句子或前后30个字符）
                    start = max(0, match.start() - 30)
                    end = min(len(text), match.end() + 30)

                    highlights.append({
                        "start": match.start(),
                        "end": match.end(),
                        "color": rule["color"],
                        "label": rule["label"],
                        "text": text[start:end].strip(),
                        "keyword": keyword,
                    })

        # 去重（相同位置只保留一个）
        highlights = SmartHighlight._deduplicate(highlights)
        return highlights

    @staticmethod
    def _deduplicate(highlights: list[dict]) -> list[dict]:
        """去重：相同起始位置只保留一个"""
        seen = set()
        result = []
        for h in highlights:
            key = (h["start"], h["end"])
            if key not in seen:
                seen.add(key)
                result.append(h)
        return result

    @staticmethod
    def get_highlights_json(text: str) -> str:
        """获取高亮数据的 JSON 格式"""
        import json
        highlights = SmartHighlight.analyze_page(text)
        return json.dumps(highlights, ensure_ascii=False)