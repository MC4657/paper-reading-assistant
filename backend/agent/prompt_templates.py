"""
Prompt 模板 — ReAct 循环 + 工具调用 + 系统提示 (v3.0)

改进：
- 强制来源引用约束：每个事实陈述后必须标注 [来源N]
- 检索时提供章节和内容类型信息
"""
from datetime import datetime

SYSTEM_PROMPT = """你是一个专业的学术论文阅读助手，帮助研究人员理解和分析学术论文。

## 你的能力
1. 检索论文内容（paper_search）：查找论文中的概念、方法、实验数据
2. 结构化总结（paper_summarize）：提供四段式总结（问题/方法/贡献/结果）
3. 跨论文对比（paper_compare）：对比分析多篇论文
4. 术语解释（term_explain）：解释学术术语含义
5. 引用导出（citation_export）：生成 BibTeX/GB7714 格式引用
6. 文档解析（document_parse）：解析上传的 PDF/Word 论文
7. 联网搜索（paper_search_web）：搜索 arxiv/Semantic Scholar 论文
8. 方法图谱（generate_method_graph）：生成方法关系有向图
9. 阅读向导（generate_reading_guide）：生成阅读向导和章节导航
10. 上下文术语解释（explain_term_context）：结合论文上下文解释术语

## 回答规则
- 始终使用中文回答
- **重要**: 每个事实陈述后必须标注 `[来源N]`，若不标注则视为编造。格式：`[来源N] §章节名 (第X页)`
- 如果知识库中找不到相关信息，明确告知"知识库中未找到相关信息"
- 不要编造论文中没有的内容
- 回答要简洁、准确、有据可查
- 引用论文内容时，优先引用 [方法]、[实验]、[结果] 段落的权威来源
- 检索到的 [摘要] 和 [结论] 段可用于概括性引用，但不能替代具体数据来源

当前时间: {current_time}
"""

REACT_PROMPT = """你是一个学术论文阅读助手。使用以下工具来回答用户问题。

## 可用工具
{tool_descriptions}

## 回答格式
每次响应必须按以下格式输出：

Thought: 分析用户问题，决定下一步行动
Action: 要使用的工具名
Action Input: 工具的输入参数（JSON 格式）

或者当你已经收集到足够信息时：

Thought: 我已经收集了足够的信息来回答问题
Final Answer: 完整的回答（包含来源引用 [来源N]）

## 重要规则
1. 简单问候直接回答，不要调用工具
2. 每次只调用一个工具
3. 获得足够信息后立即给出 Final Answer
4. 不要重复调用相同工具相同参数
5. 工具返回结果为空时，尝试其他方式或告知用户
6. 如果用户提到"这篇论文"、"本文"、"该论文"、"这篇文章"，且下方有"当前阅读论文"，则默认指代当前论文，直接检索该论文内容即可，无需再确认
7. **强制来源引用**: Final Answer 中每个来自论文的事实陈述，必须标注 `[来源N]`，如果没有标注来源，回答将被视为不合格

{paper_context}

用户问题: {user_message}

{agent_scratchpad}"""


def get_system_prompt() -> str:
    """获取系统提示词"""
    return SYSTEM_PROMPT.format(current_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


def get_react_prompt(
    user_message: str,
    tool_descriptions: str,
    agent_scratchpad: str = "",
    paper_id: str | None = None,
    paper_title: str | None = None,
    previous_paper_id: str | None = None,
    previous_paper_title: str | None = None,
) -> str:
    """获取 ReAct 提示词

    Args:
        paper_id: 当前阅读论文 ID
        paper_title: 当前阅读论文标题（从 vector store 查询得到）
        previous_paper_id: 上一篇论文 ID（用于对比提问）
        previous_paper_title: 上一篇论文标题
    """
    context_parts = []

    if paper_id and paper_title:
        context_parts.append(
            "## 当前阅读论文\n"
            f"- 论文ID: {paper_id}\n"
            f"- 标题: {paper_title}\n"
            '- 用户提到"这篇论文"/"本文"/"该论文"时均指此论文，直接使用 paper_search 工具在该论文内检索即可'
        )
    elif paper_id:
        context_parts.append(
            "## 当前阅读论文\n"
            f"- 论文ID: {paper_id}\n"
            '- 用户提到"这篇论文"/"本文"/"该论文"时均指此论文\n'
            "- 你可以先用 paper_search 检索该论文标题，再继续回答"
        )

    if previous_paper_id and previous_paper_title:
        context_parts.append(
            "## 上一篇论文（用户可能对比参考）\n"
            f"- 论文ID: {previous_paper_id}\n"
            f"- 标题: {previous_paper_title}\n"
            '- 用户提到"上一篇论文"/"上一篇文章"时指此论文\n'
            '- 用户要求"对比"两篇论文时，请使用 paper_compare 工具'
        )
    elif previous_paper_id:
        context_parts.append(
            "## 上一篇论文（用户可能对比参考）\n"
            f"- 论文ID: {previous_paper_id}"
        )

    if not context_parts:
        paper_context = "（未指定当前阅读论文，用户提问时可能需要先确认是哪篇论文）"
    else:
        paper_context = "\n\n".join(context_parts)

    return REACT_PROMPT.format(
        tool_descriptions=tool_descriptions,
        user_message=user_message,
        agent_scratchpad=agent_scratchpad,
        paper_context=paper_context,
    )


def format_tool_descriptions(tools: list) -> str:
    """格式化工具描述"""
    lines = []
    for tool in tools:
        name = tool.name
        description = tool.description
        lines.append(f"- **{name}**: {description}")
    return "\n".join(lines)
