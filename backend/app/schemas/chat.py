import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ChatStreamRequest(BaseModel):
    """Request payload for sending a message to the streaming RAG agent."""

    message: str = Field(..., min_length=1)
    session_id: uuid.UUID | None = None


class ChatSessionResponse(BaseModel):
    """Serialized chat session metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    created_at: datetime


class ChatMessageResponse(BaseModel):
    """Serialized chat message including citations and executed tool actions."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    role: str
    content: str
    citations: list[dict[str, Any]]
    tool_actions: list[dict[str, Any]]
    created_at: datetime
