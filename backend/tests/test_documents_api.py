import uuid
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.models.document import Document
from app.models.user import User
from tests.conftest import FakeAsyncSession


@pytest.mark.asyncio
async def test_staff_upload_rbac_and_validation(
    client: AsyncClient,
    demo_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scheduled_calls: list[uuid.UUID] = []

    async def fake_bg_task(doc_id: uuid.UUID, file_bytes: bytes) -> dict[str, str]:
        scheduled_calls.append(doc_id)
        return {"document_id": str(doc_id), "status": "INDEXED"}

    monkeypatch.setattr("app.api.v1.documents.run_ingestion_task", fake_bg_task)

    it_staff = demo_users["it_staff"]
    it_token = create_access_token(str(it_staff.id), it_staff.role, it_staff.department)

    # STAFF cannot upload to HR or ALL
    forbidden_hr = await client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {it_token}"},
        data={"department_scope": "HR"},
        files={"file": ("secret.md", b"# HR", "text/markdown")},
    )
    assert forbidden_hr.status_code == 403

    forbidden_all = await client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {it_token}"},
        data={"department_scope": "ALL"},
        files={"file": ("all.md", b"# ALL", "text/markdown")},
    )
    assert forbidden_all.status_code == 403

    # STAFF can upload to their own department (IT)
    allowed_it = await client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {it_token}"},
        data={"department_scope": "IT", "title": "IT Runbook"},
        files={"file": ("runbook.md", b"# VPN Runbook", "text/markdown")},
    )
    assert allowed_it.status_code == 201
    body = allowed_it.json()
    assert body["department_scope"] == "IT"
    assert body["status"] == "PENDING"
    assert body["title"] == "IT Runbook"
    assert len(scheduled_calls) == 1

    # Unsupported file type rejected
    bad_ext = await client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {it_token}"},
        data={"department_scope": "IT"},
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400


@pytest.mark.asyncio
async def test_list_and_delete_documents_rbac(
    client: AsyncClient,
    fake_db: FakeAsyncSession,
    demo_users: dict[str, User],
) -> None:
    admin = demo_users["admin"]
    it_staff = demo_users["it_staff"]
    now = datetime.now(UTC)

    doc_all = Document(
        id=uuid.uuid4(),
        title="Attendance Policy",
        filename="kintai_policy.md",
        file_type="md",
        department_scope="ALL",
        status="INDEXED",
        chunk_count=2,
        uploaded_by=admin.id,
        created_at=now,
    )
    doc_it = Document(
        id=uuid.uuid4(),
        title="IT Security",
        filename="it_security_guideline.md",
        file_type="md",
        department_scope="IT",
        status="INDEXED",
        chunk_count=2,
        uploaded_by=it_staff.id,
        created_at=now,
    )
    doc_hr = Document(
        id=uuid.uuid4(),
        title="HR Salary Grade",
        filename="hr_salary_grade.md",
        file_type="md",
        department_scope="HR",
        status="INDEXED",
        chunk_count=2,
        uploaded_by=admin.id,
        created_at=now,
    )
    fake_db.documents.extend([doc_all, doc_it, doc_hr])

    it_token = create_access_token(str(it_staff.id), it_staff.role, it_staff.department)
    admin_token = create_access_token(str(admin.id), admin.role, admin.department)

    # IT staff only sees ALL + IT
    it_list = await client.get(
        "/api/v1/documents",
        headers={"Authorization": f"Bearer {it_token}"},
    )
    assert it_list.status_code == 200
    it_titles = {d["title"] for d in it_list.json()}
    assert it_titles == {"Attendance Policy", "IT Security"}

    # ADMIN sees all 3
    admin_list = await client.get(
        "/api/v1/documents",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_list.status_code == 200
    assert len(admin_list.json()) == 3

    # IT staff cannot delete HR doc uploaded by admin
    del_forbidden = await client.delete(
        f"/api/v1/documents/{doc_hr.id}",
        headers={"Authorization": f"Bearer {it_token}"},
    )
    assert del_forbidden.status_code == 403

    # IT staff can delete their own uploaded IT doc
    del_own = await client.delete(
        f"/api/v1/documents/{doc_it.id}",
        headers={"Authorization": f"Bearer {it_token}"},
    )
    assert del_own.status_code == 204

    # ADMIN can delete HR doc
    del_admin = await client.delete(
        f"/api/v1/documents/{doc_hr.id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert del_admin.status_code == 204
