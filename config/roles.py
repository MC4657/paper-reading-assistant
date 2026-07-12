"""
三级权限定义：guest / user / admin
"""
from enum import Enum
from typing import Set


class Role(str, Enum):
    GUEST = "guest"
    USER = "user"
    ADMIN = "admin"


# 各角色可访问的工具
ROLE_TOOL_PERMISSIONS: dict[Role, Set[str]] = {
    Role.GUEST: {
        "paper_search",
        "paper_summarize",
        "term_explain",
        "document_parse",
        "paper_search_web",
        "generate_reading_guide",
        "explain_term_context",
    },
    Role.USER: {
        "paper_search",
        "paper_summarize",
        "paper_compare",
        "term_explain",
        "citation_export",
        "document_parse",
        "paper_search_web",
        "generate_method_graph",
        "generate_reading_guide",
        "explain_term_context",
    },
    Role.ADMIN: {
        "paper_search",
        "paper_summarize",
        "paper_compare",
        "term_explain",
        "citation_export",
        "document_parse",
        "paper_search_web",
        "generate_method_graph",
        "generate_reading_guide",
        "explain_term_context",
    },
}

# 默认角色
DEFAULT_ROLE = Role.USER