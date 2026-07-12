"""
方法图谱 — 从论文中提取方法名并构建关系图
"""
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class MethodGraph:
    """方法图谱构建器"""

    # 常见方法/模型名模式
    METHOD_PATTERNS = [
        # 大写缩写: CNN, RNN, BERT, GPT
        (r"\b([A-Z]{2,}(?:-[A-Z]+\d*)?)\b", "abbreviation"),
        # 大写字母+数字: ResNet50, BERT-base
        (r"\b([A-Z][a-z]+[-]?\d+)\b", "named_model"),
        # 中文方法名: 卷积神经网络, 自注意力机制
        (r"([\u4e00-\u9fff]{2,}(?:网络|模型|机制|算法|方法|架构|模块))", "cn_method"),
    ]

    # 关系触发词
    RELATION_PATTERNS = [
        (r"based on|基于|inspired by|受.*启发", "based_on"),
        (r"extend|扩展|改进|improve|enhance", "extends"),
        (r"compare|对比|优于|outperform|vs\.?|versus", "compares"),
        (r"combine|结合|融合|integrate|ensemble", "combines"),
        (r"propose|提出|introduce|引入", "proposes"),
    ]

    @staticmethod
    def extract_methods(text: str) -> list[dict]:
        """
        提取方法/模型名

        Returns:
            [{"name": str, "type": str, "mentions": int}, ...]
        """
        methods = {}
        for pattern, method_type in MethodGraph.METHOD_PATTERNS:
            for match in re.finditer(pattern, text):
                name = match.group(1)
                if name not in methods:
                    methods[name] = {"name": name, "type": method_type, "mentions": 0}
                methods[name]["mentions"] += 1

        # 过滤：至少出现2次
        result = [m for m in methods.values() if m["mentions"] >= 2]
        return sorted(result, key=lambda x: x["mentions"], reverse=True)

    @staticmethod
    def extract_relations(text: str, methods: list[str]) -> list[dict]:
        """
        提取方法间关系

        Returns:
            [{"source": str, "target": str, "relation": str}, ...]
        """
        relations = []
        method_names = set(m["name"] for m in methods)

        for pattern, relation_type in MethodGraph.RELATION_PATTERNS:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                # 在匹配附近查找方法名
                context = text[max(0, match.start() - 100):match.end() + 100]
                found_methods = [m for m in method_names if m in context]

                if len(found_methods) >= 2:
                    relations.append({
                        "source": found_methods[0],
                        "target": found_methods[1],
                        "relation": relation_type,
                    })

        return relations

    @staticmethod
    def build_graph(text: str) -> dict:
        """
        构建方法图谱

        Returns:
            {
                "nodes": [{"id": str, "label": str, "type": str, "size": int}, ...],
                "edges": [{"source": str, "target": str, "relation": str}, ...],
            }
        """
        methods = MethodGraph.extract_methods(text)
        method_names = [m["name"] for m in methods]
        relations = MethodGraph.extract_relations(text, methods)

        nodes = [
            {
                "id": m["name"],
                "label": m["name"],
                "type": m["type"],
                "size": min(m["mentions"] * 5, 50),
            }
            for m in methods[:20]  # 最多20个节点
        ]

        return {
            "nodes": nodes,
            "edges": relations[:30],  # 最多30条边
        }


# 全局单例
method_graph = MethodGraph()