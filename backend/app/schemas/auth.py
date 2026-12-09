import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    """Login credentials payload."""

    email: str = Field(..., examples=["admin@demo.jp"])
    password: str = Field(..., min_length=1, examples=["Password123!"])


class UserResponse(BaseModel):
    """Public user profile returned by auth endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: str
    department: str
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT access token response paired with user metadata."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse
