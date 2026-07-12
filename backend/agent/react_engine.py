"""
ReAct 引擎 — Think→Act→Observe→Answer 循环
"""
from __future__ import annotations

import json
import logging
import re
from typing import AsyncGenerator

from backend.agent.llm_client import llm_client
from backend.agent.prompt_templates import (
    get_system_prompt,
    get_react_prompt,
    format_tool_descriptions,
)
from backend.tools.tool_registry import tool_registry
from config.settings import MAX_ITERATIONS
from config.roles import Role

logger = logging.getLogger(__name__)


class ReActEngine:
    """ReAct 循环引擎"""

    def __init__(self):
        self.llm = llm_client
        self.registry = tool_registry

    async def run(
        self,
        user_message: str,
        role: Role = Role.USER,
        model: str | None = None,
        paper_id: str | None = None,
        previous_paper_id: str | None = None,
    ) -> AsyncGenerator[dict, None]:
        """
        执行 ReAct 循环，流式返回事件

        Args:
            paper_id: 当前阅读的论文 ID，用于 RAG 检索

        Yields:
            事件字典:
            {
                "type": "thought" | "action" | "observation" | "answer" | "error",
                "content": str,
                "tool_name": str | None,
                "tool_input": dict | None,
            }
        """
        # 简单问候：直接回答，不调用工具
        if self._is_simple_greeting(user_message):
            yield {
                "type": "answer",
                "content": "你好！我是论文阅读助手，可以帮你检索论文内容、总结论文、解释术语、对比方法等。有什么可以帮助你的？",
                "tool_name": None,
                "tool_input": None,
            }
            return

        system_prompt = get_system_prompt()
        scratchpad = ""
        tool_descriptions = format_tool_descriptions(
            list(self.registry._tools.values())
        )

        # 查询当前论文标题
        paper_title = None
        previous_paper_title = None
        if paper_id or previous_paper_id:
            try:
                from backend.rag.vector_store import vector_store as vs
                all_papers = vs.get_all_papers()
                for p in all_papers:
                    if paper_id and p.get("paper_id") == paper_id:
                        paper_title = p.get("title", "")
                    if previous_paper_id and p.get("paper_id") == previous_paper_id:
                        previous_paper_title = p.get("title", "")
                if paper_title:
                    logger.info(f"当前论文: {paper_title} ({paper_id})")
                if previous_paper_title:
                    logger.info(f"上一论文: {previous_paper_title} ({previous_paper_id})")
            except Exception as e:
                logger.warning(f"查询论文标题失败: {e}")

        messages = [
            {"role": "system", "content": system_prompt},
        ]

        # 记录已使用的工具调用，避免重复死循环
        tool_call_history = set()

        for iteration in range(1, MAX_ITERATIONS + 1):
            logger.info(f"ReAct 迭代 {iteration}/{MAX_ITERATIONS}")

            react_prompt = get_react_prompt(
                user_message=user_message,
                tool_descriptions=tool_descriptions,
                agent_scratchpad=scratchpad,
                paper_id=paper_id,
                paper_title=paper_title,
                previous_paper_id=previous_paper_id,
                previous_paper_title=previous_paper_title,
            )
            messages.append({"role": "user", "content": react_prompt})

            # 调用 LLM
            full_response = ""
            try:
                async for chunk in self.llm.chat(messages, model=model):
                    full_response += chunk
            except Exception as e:
                logger.error(f"LLM 调用失败: {e}")
                yield {
                    "type": "error",
                    "content": f"模型调用失败: {e}",
                    "tool_name": None,
                    "tool_input": None,
                }
                return

            # 解析响应
            thought, action, action_input, final_answer = self._parse_response(full_response)

            if thought:
                yield {
                    "type": "thought",
                    "content": thought,
                    "tool_name": None,
                    "tool_input": None,
                }

            # 如果有 Final Answer，直接返回
            if final_answer:
                yield {
                    "type": "answer",
                    "content": final_answer,
                    "tool_name": None,
                    "tool_input": None,
                }
                return

            # 如果有 Action，执行工具
            if action:
                # 检测重复工具调用
                call_key = f"{action}:{json.dumps(action_input, sort_keys=True, ensure_ascii=False)}"
                if call_key in tool_call_history:
                    logger.warning(f"检测到重复工具调用: {call_key}，强制推进")
                    scratchpad += (
                        f"\n[系统提示] 你已重复调用 {action}({json.dumps(action_input, ensure_ascii=False)})，"
                        f"该调用已执行过且结果相同。请基于已有信息直接给出 Final Answer，"
                        f"或尝试不同的检索关键词/工具。禁止重复相同调用。\n"
                    )
                    messages.append({"role": "user", "content": f"[系统提示] 禁止重复调用已执行过的工具: {action} {json.dumps(action_input, ensure_ascii=False)}。请基于已有信息给出最终回答。"})
                    continue
                tool_call_history.add(call_key)

                yield {
                    "type": "action",
                    "content": f"调用工具: {action}",
                    "tool_name": action,
                    "tool_input": action_input,
                }

                observation = await self._execute_tool(action, action_input, role)
                yield {
                    "type": "observation",
                    "content": observation,
                    "tool_name": action,
                    "tool_input": action_input,
                }

                # 更新 scratchpad
                scratchpad += f"\nThought: {thought}\n"
                scratchpad += f"Action: {action}\n"
                scratchpad += f"Action Input: {json.dumps(action_input, ensure_ascii=False)}\n"
                scratchpad += f"Observation: {observation}\n"

                # 将 assistant 响应加入消息历史
                messages.append({"role": "assistant", "content": full_response})
                continue

            # 无法解析，尝试直接作为回答
            yield {
                "type": "answer",
                "content": full_response.strip(),
                "tool_name": None,
                "tool_input": None,
            }
            return

        # 达到最大迭代次数 — 尝试最后一次 LLM 调用强制输出答案
        logger.warning("达到最大迭代次数，尝试最后一次强制回答")
        force_prompt = (
            f"你已经收集了以下信息:\n{scratchpad[-2000:]}\n\n"
            f"请基于以上所有信息，直接回答用户问题（使用 Final Answer 格式）: {user_message}"
        )
        messages.append({"role": "user", "content": force_prompt})
        try:
            full_response = ""
            async for chunk in self.llm.chat(messages, model=model):
                full_response += chunk
            _, _, _, final_answer = self._parse_response(full_response)
            if final_answer:
                yield {
                    "type": "answer",
                    "content": final_answer,
                    "tool_name": None,
                    "tool_input": None,
                }
                return
        except Exception:
            pass

        yield {
            "type": "error",
            "content": "已达到最大推理步数，无法完成任务。请尝试换个方式提问。",
            "tool_name": None,
            "tool_input": None,
        }

    def _is_simple_greeting(self, message: str) -> bool:
        """判断是否为简单问候"""
        greetings = ["你好", "您好", "hello", "hi", "嗨", "hey", "在吗", "在不在"]
        msg = message.strip().lower()
        return any(msg == g or msg.startswith(g) for g in greetings) and len(message) < 20

    def _parse_response(self, response: str) -> tuple:
        """
        解析 LLM 响应，提取 Thought / Action / Final Answer

        Returns:
            (thought, action, action_input, final_answer)
        """
        thought = None
        action = None
        action_input = None
        final_answer = None

        # 提取 Thought
        thought_match = re.search(r"Thought:\s*(.+?)(?:\n|$)", response, re.DOTALL)
        if thought_match:
            thought = thought_match.group(1).strip()

        # 提取 Final Answer（贪婪捕获到字符串末尾，支持多段落回答）
        fa_match = re.search(r"Final Answer:\s*(.+)$", response, re.DOTALL)
        if fa_match:
            final_answer = fa_match.group(1).strip()

        # 提取 Action
        action_match = re.search(r"Action:\s*(\w+)", response)
        if action_match:
            action = action_match.group(1).strip()

        # 提取 Action Input
        ai_match = re.search(r"Action Input:\s*(.+?)(?:\n|$)", response, re.DOTALL)
        if ai_match:
            ai_text = ai_match.group(1).strip()
            try:
                action_input = json.loads(ai_text)
            except json.JSONDecodeError:
                # 尝试解析为纯文本
                action_input = {"query": ai_text}

        return thought, action, action_input, final_answer

    async def _execute_tool(
        self,
        tool_name: str,
        action_input: dict | None,
        role: Role,
    ) -> str:
        """执行工具并返回格式化结果"""
        if action_input is None:
            action_input = {}

        result = await self.registry.execute(tool_name, role=role, **action_input)

        if result.get("success"):
            return result.get("result", "工具执行成功但无返回内容")
        return f"工具执行失败: {result.get('error', '未知错误')}"


# 全局单例
react_engine = ReActEngine()