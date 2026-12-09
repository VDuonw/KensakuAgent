import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NippouCreate(BaseModel):
    """Request payload for creating a daily report (日報)."""

    done_tasks: str = Field(..., min_length=1)
    issues: str = ""
    next_plan: str = Field(..., min_length=1)
    report_date: date | None = None


class NippouResponse(BaseModel):
    """Serialized daily report (日報) record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    report_date: date
    done_tasks: str
    issues: str
    next_plan: str
    created_at: datetime


class TicketCreate(BaseModel):
    """Request payload for creating an internal support ticket."""

    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1)
    priority: Literal["LOW", "MEDIUM", "HIGH"] = "MEDIUM"
    target_department: Literal["IT", "HR", "SALES", "GENERAL"]


class TicketStatusUpdate(BaseModel):
    """Request payload for transitioning a ticket's workflow status."""

    status: Literal["OPEN", "IN_PROGRESS", "RESOLVED"]


class TicketResponse(BaseModel):
    """Serialized internal support ticket record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_by: uuid.UUID
    title: str
    description: str
    priority: str
    target_department: str
    status: str
    created_at: datetime
