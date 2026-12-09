import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    """Serialized internal document metadata returned by document endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    filename: str
    file_type: str
    department_scope: str
    status: str
    chunk_count: int
    error_message: str | None = None
    uploaded_by: uuid.UUID | None = None
    created_at: datetime
