"""
统一 LLM 适配器 — 同时支持 DeepSeek 和 Ollama 本地模型
"""
from __future__ import annotations

import logging
from typing import AsyncGenerator

from openai import AsyncOpenAI

from config.settings import (
    DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL,
    OLLAMA_BASE_URL, DEFAULT_MODEL,
    MAX_TOKENS, TEMPERATURE, TOP_P,
)

logger = logging.getLogger(__name__)


class LLMClient:
    """统一 LLM 客户端，适配 DeepSeek + Ollama"""

    def __init__(self):
        self._deepseek_client: AsyncOpenAI | None = None
        self._ollama_client: AsyncOpenAI | None = None

    @property
    def deepseek_client(self) -> AsyncOpenAI:
        if self._deepseek_client is None:
            self._deepseek_client = AsyncOpenAI(
                api_key=DEEPSEEK_API_KEY,
                base_url=DEEPSEEK_BASE_URL,
            )
        return self._deepseek_client

    @property
    def ollama_client(self) -> AsyncOpenAI:
        if self._ollama_client is None:
            self._ollama_client = AsyncOpenAI(
                api_key="ollama",
                base_url=f"{OLLAMA_BASE_URL}/v1",
            )
        return self._ollama_client

    def _get_client(self, model: str) -> AsyncOpenAI:
        """根据模型名选择客户端"""
        if model in ("deepseek-chat", DEFAULT_MODEL):
            return self.deepseek_client
        return self.ollama_client

    async def chat(
        self,
        messages: list[dict],
        model: str | None = None,
        stream: bool = True,
    ) -> AsyncGenerator[str, None]:
        """
        流式对话

        Args:
            messages: [{"role": "user/system/assistant", "content": "..."}]
            model: 模型名，默认使用 DEFAULT_MODEL
            stream: 是否流式返回

        Yields:
            流式文本片段
        """
        model = model or DEFAULT_MODEL
        client = self._get_client(model)

        try:
            response = await client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=MAX_TOKENS,
                temperature=TEMPERATURE,
                top_p=TOP_P,
                stream=stream,
            )

            if stream:
                async for chunk in response:
                    delta = chunk.choices[0].delta
                    if delta.content:
                        yield delta.content
            else:
                content = response.choices[0].message.content
                if content:
                    yield content

        except Exception as e:
            logger.error(f"LLM 调用失败 [{model}]: {e}")
            raise

    async def chat_complete(
        self,
        messages: list[dict],
        model: str | None = None,
    ) -> str:
        """非流式对话，返回完整响应"""
        model = model or DEFAULT_MODEL
        client = self._get_client(model)

        response = await client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=MAX_TOKENS,
            temperature=TEMPERATURE,
            top_p=TOP_P,
            stream=False,
        )

        content = response.choices[0].message.content
        return content.strip() if content else ""


# 全局单例
llm_client = LLMClient()