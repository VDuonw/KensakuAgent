import uuid
from datetime import UTC, date, datetime
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.database import get_db
from app.core.security import hash_password
from app.main import app
from app.models.business import NippouReport, Ticket
from app.models.chat import ChatMessage, ChatSession
from app.models.document import Document, DocumentChunk
from app.models.user import User


class FakeScalars:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def all(self) -> list[Any]:
        return list(self._items)


class FakeResult:
    """Minimal SQLAlchemy Result stub supporting scalar_one_or_none, scalars, and all."""

    def __init__(self, scalar: Any = None, rows: list[Any] | None = None) -> None:
        self._scalar = scalar
        self._rows = rows if rows is not None else ([] if scalar is None else [scalar])

    def scalar_one_or_none(self) -> Any:
        return self._scalar

    def scalars(self) -> FakeScalars:
        return FakeScalars(self._rows)

    def all(self) -> list[Any]:
        return list(self._rows)


class FakeAsyncSession:
    """In-memory fake AsyncSession for unit testing auth, documents, chat, and business APIs."""

    def __init__(self, users: list[User] | None = None) -> None:
        self.users: list[User] = list(users or [])
        self.documents: list[Document] = []
        self.chunks: list[DocumentChunk] = []
        self.chat_sessions: list[ChatSession] = []
        self.chat_messages: list[ChatMessage] = []
        self.nippou_reports: list[NippouReport] = []
        self.tickets: list[Ticket] = []
        self.committed = False

    async def execute(self, stmt: Any) -> FakeResult:
        stmt_text = str(stmt)
        params = stmt.compile().params

        if "DELETE FROM document_chunks" in stmt_text:
            doc_id = next((v for k, v in params.items() if "document_id" in k), None)
            if doc_id is not None:
                self.chunks = [c for c in self.chunks if c.document_id != doc_id]
            return FakeResult()

        if "FROM users" in stmt_text and "JOIN" not in stmt_text:
            for key, val in params.items():
                if "email" in key:
                    match = next((u for u in self.users if u.email == val), None)
                    return FakeResult(scalar=match)
                if "id" in key:
                    match = next((u for u in self.users if u.id == val), None)
                    return FakeResult(scalar=match)

        if "FROM documents" in stmt_text and "JOIN" not in stmt_text:
            for key, val in params.items():
                if "filename" in key:
                    match = next((d for d in self.documents if d.filename == val), None)
                    return FakeResult(scalar=match)
                if "id" in key:
                    match = next((d for d in self.documents if d.id == val), None)
                    return FakeResult(scalar=match)

            allowed_scopes = next(
                (val for key, val in params.items() if "department_scope" in key),
                None,
            )
            docs = list(self.documents)
            if allowed_scopes is not None:
                docs = [d for d in docs if d.department_scope in allowed_scopes]
            docs.sort(key=lambda d: d.created_at, reverse=True)
            return FakeResult(rows=docs)

        if "FROM chat_sessions" in stmt_text:
            session_id = next((v for k, v in params.items() if k.startswith("id")), None)
            if session_id is not None:
                match = next((s for s in self.chat_sessions if s.id == session_id), None)
                return FakeResult(scalar=match)
            user_id = next((v for k, v in params.items() if "user_id" in k), None)
            sessions = [
                s for s in self.chat_sessions if user_id is None or s.user_id == user_id
            ]
            sessions.sort(key=lambda s: s.created_at, reverse=True)
            return FakeResult(rows=sessions)

        if "FROM chat_messages" in stmt_text:
            session_id = next((v for k, v in params.items() if "session_id" in k), None)
            msgs = [
                m for m in self.chat_messages if session_id is None or m.session_id == session_id
            ]
            msgs.sort(key=lambda m: m.created_at)
            return FakeResult(rows=msgs)

        if "FROM nippou_reports" in stmt_text:
            reports = list(self.nippou_reports)
            user_id = next((v for k, v in params.items() if "user_id" in k), None)
            if user_id is not None:
                reports = [r for r in reports if r.user_id == user_id]
            dept = next((v for k, v in params.items() if "department" in k), None)
            if dept is not None:
                dept_user_ids = {u.id for u in self.users if u.department == dept}
                reports = [r for r in reports if r.user_id in dept_user_ids]
            rep_date = next((v for k, v in params.items() if "report_date" in k), None)
            if rep_date is not None:
                reports = [r for r in reports if r.report_date == rep_date]
            reports.sort(key=lambda r: (r.report_date, r.created_at), reverse=True)
            return FakeResult(rows=reports)

        if "FROM tickets" in stmt_text:
            ticket_id = next((v for k, v in params.items() if k.startswith("id")), None)
            if ticket_id is not None:
                match = next((t for t in self.tickets if t.id == ticket_id), None)
                return FakeResult(scalar=match)

            tickets = list(self.tickets)
            target_dept = next((v for k, v in params.items() if "target_department" in k), None)
            created_by = next((v for k, v in params.items() if "created_by" in k), None)
            if target_dept is not None and created_by is not None:
                tickets = [
                    t
                    for t in tickets
                    if t.target_department == target_dept or t.created_by == created_by
                ]
            elif created_by is not None:
                tickets = [t for t in tickets if t.created_by == created_by]

            status_val = next((v for k, v in params.items() if "status" in k), None)
            if status_val is not None:
                tickets = [t for t in tickets if t.status == status_val]
            tickets.sort(key=lambda t: t.created_at, reverse=True)
            return FakeResult(rows=tickets)

        return FakeResult()

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(UTC)

        if isinstance(obj, User):
            self.users.append(obj)
        elif isinstance(obj, Document):
            if obj.status is None:
                obj.status = "PENDING"
            if obj.chunk_count is None:
                obj.chunk_count = 0
            self.documents.append(obj)
        elif isinstance(obj, DocumentChunk):
            self.chunks.append(obj)
        elif isinstance(obj, ChatSession):
            if obj.title is None:
                obj.title = "New Chat"
            self.chat_sessions.append(obj)
        elif isinstance(obj, ChatMessage):
            if obj.citations is None:
                obj.citations = []
            if obj.tool_actions is None:
                obj.tool_actions = []
            self.chat_messages.append(obj)
        elif isinstance(obj, NippouReport):
            if obj.report_date is None:
                obj.report_date = date.today()
            if obj.issues is None:
                obj.issues = ""
            self.nippou_reports.append(obj)
        elif isinstance(obj, Ticket):
            if obj.priority is None:
                obj.priority = "MEDIUM"
            if obj.status is None:
                obj.status = "OPEN"
            self.tickets.append(obj)

    async def delete(self, obj: Any) -> None:
        if isinstance(obj, Document):
            self.documents = [d for d in self.documents if d.id != obj.id]
            self.chunks = [c for c in self.chunks if c.document_id != obj.id]
        elif isinstance(obj, ChatSession):
            self.chat_sessions = [s for s in self.chat_sessions if s.id != obj.id]
            self.chat_messages = [m for m in self.chat_messages if m.session_id != obj.id]

    async def flush(self) -> None:
        return None

    async def refresh(self, obj: Any) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True


@pytest.fixture
def demo_users() -> dict[str, User]:
    now = datetime.now(UTC)
    hashed = hash_password("Password123!")
    return {
        "admin": User(
            id=uuid.UUID("11111111-1111-1111-1111-111111111111"),
            email="admin@demo.jp",
            password_hash=hashed,
            full_name="管理者 太郎 (Admin)",
            role="ADMIN",
            department="GENERAL",
            created_at=now,
        ),
        "it_staff": User(
            id=uuid.UUID("22222222-2222-2222-2222-222222222222"),
            email="tanaka@demo.jp",
            password_hash=hashed,
            full_name="田中 健太 (IT Staff)",
            role="STAFF",
            department="IT",
            created_at=now,
        ),
        "hr_staff": User(
            id=uuid.UUID("44444444-4444-4444-4444-444444444444"),
            email="sato@demo.jp",
            password_hash=hashed,
            full_name="佐藤 美咲 (HR Staff)",
            role="STAFF",
            department="HR",
            created_at=now,
        ),
        "manager": User(
            id=uuid.UUID("33333333-3333-3333-3333-333333333333"),
            email="manager@demo.jp",
            password_hash=hashed,
            full_name="鈴木 一郎 (Manager)",
            role="MANAGER",
            department="HR",
            created_at=now,
        ),
    }


@pytest.fixture
def fake_db(demo_users: dict[str, User]) -> FakeAsyncSession:
    return FakeAsyncSession(users=list(demo_users.values()))


@pytest.fixture
async def client(fake_db: FakeAsyncSession) -> AsyncClient:
    async def override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client
    app.dependency_overrides.clear()
