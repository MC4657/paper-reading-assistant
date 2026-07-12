"""
工具初始化 — 注册全部 10 种工具
"""
import logging

from backend.tools.tool_registry import tool_registry
from backend.tools.paper_search import PaperSearchTool
from backend.tools.paper_summarize import PaperSummarizeTool
from backend.tools.paper_compare import PaperCompareTool
from backend.tools.term_explain import TermExplainTool
from backend.tools.citation_export import CitationExportTool
from backend.tools.document_parse import DocumentParseTool
from backend.tools.paper_search_web import PaperSearchWebTool
from backend.tools.method_graph import MethodGraphTool
from backend.tools.reading_guide import ReadingGuideTool
from backend.tools.explain_term_context import ExplainTermContextTool

logger = logging.getLogger(__name__)


def register_all_tools():
    """注册全部 10 种工具"""
    tools = [
        PaperSearchTool(),          # ① 论文检索
        PaperSummarizeTool(),       # ② 结构化总结
        PaperCompareTool(),         # ③ 跨论文对比
        TermExplainTool(),          # ④ 术语解释
        CitationExportTool(),       # ⑤ 引用导出
        DocumentParseTool(),        # ⑥ 文档解析入库
        PaperSearchWebTool(),       # ⑦ 联网搜索
        MethodGraphTool(),          # ⑧ 方法图谱
        ReadingGuideTool(),         # ⑨ 阅读向导
        ExplainTermContextTool(),   # ⑩ 上下文术语解释
    ]

    for tool in tools:
        tool_registry.register(tool)

    logger.info(f"全部 {len(tools)} 种工具注册完成")
    return tool_registry