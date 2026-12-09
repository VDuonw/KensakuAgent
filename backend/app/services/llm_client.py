import hashlib
import math
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

from openai import AsyncOpenAI

from app.core.config import settings


def _deterministic_embedding(text: str, dim: int) -> list[float]:
    """Generate a deterministic, L2-normalized pseudo-embedding for offline/CI mode."""
    values: list[float] = []
    counter = 0
    while len(values) < dim:
        digest = hashlib.sha256(f"{counter}:{text}".encode()).digest()
        for idx in range(0, len(digest), 4):
            if len(values) >= dim:
                break
            chunk = int.from_bytes(digest[idx : idx + 4], byteorder="big", signed=False)
            values.append((chunk / 0xFFFFFFFF) * 2.0 - 1.0)
        counter += 1

    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


class LLMClient:
    """Unified async OpenAI-compatible client for embeddings and streaming chat."""

    def __init__(self) -> None:
        self._client: AsyncOpenAI | None = None

    @property
    def client(self) -> AsyncOpenAI:
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=settings.LLM_API_KEY or "mock-api-key",
                base_url=settings.LLM_BASE_URL,
            )
        return self._client

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate fixed-dimension embeddings for a batch of texts."""
        if not texts:
            return []

        if settings.MOCK_LLM:
            return [_deterministic_embedding(text, settings.EMBEDDING_DIM) for text in texts]

        response = await self.client.embeddings.create(
            model=settings.EMBEDDING_MODEL,
            input=texts,
            dimensions=settings.EMBEDDING_DIM,
        )
        return [item.embedding for item in response.data]

    async def chat_completion_stream(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        temperature: float = 0.2,
    ) -> AsyncIterator[Any]:
        """Stream chat completion chunks with optional tool-calling definitions."""
        if settings.MOCK_LLM:
            async for chunk in self._mock_chat_stream(messages):
                yield chunk
            return

        kwargs: dict[str, Any] = {
            "model": settings.LLM_MODEL,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }
        if tools:
            kwargs["tools"] = tools
            if tool_choice is not None:
                kwargs["tool_choice"] = tool_choice

        stream = await self.client.chat.completions.create(**kwargs)
        async for chunk in stream:
            yield chunk

    async def _mock_chat_stream(self, messages: list[dict[str, Any]]) -> AsyncIterator[Any]:
        """Yield deterministic mock stream chunks matching OpenAI delta structure."""
        last_user = next(
            (m.get("content", "") for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        reply = f"[MOCK_LLM] Received query: {last_user}"
        for idx in range(0, len(reply), 24):
            piece = reply[idx : idx + 24]
            yield SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        delta=SimpleNamespace(content=piece, tool_calls=None),
                        finish_reason=None,
                    )
                ]
            )
        yield SimpleNamespace(
            choices=[
                SimpleNamespace(
                    delta=SimpleNamespace(content=None, tool_calls=None),
                    finish_reason="stop",
                )
            ]
        )


llm_client = LLMClient()
