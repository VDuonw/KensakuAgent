import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.models.user import User


@pytest.mark.asyncio
async def test_nippou_create_and_rbac_scoping(
    client: AsyncClient,
    demo_users: dict[str, User],
) -> None:
    admin = demo_users["admin"]
    it_staff = demo_users["it_staff"]
    hr_staff = demo_users["hr_staff"]
    hr_manager = demo_users["manager"]

    admin_token = create_access_token(str(admin.id), admin.role, admin.department)
    it_token = create_access_token(str(it_staff.id), it_staff.role, it_staff.department)
    hr_token = create_access_token(str(hr_staff.id), hr_staff.role, hr_staff.department)
    mgr_token = create_access_token(str(hr_manager.id), hr_manager.role, hr_manager.department)

    res_it = await client.post(
        "/api/v1/nippou",
        headers={"Authorization": f"Bearer {it_token}"},
        json={
            "done_tasks": "Implemented Hybrid RAG retrieval",
            "issues": "",
            "next_plan": "Write evaluation script",
            "report_date": "2026-12-02",
        },
    )
    assert res_it.status_code == 201

    res_hr = await client.post(
        "/api/v1/nippou",
        headers={"Authorization": f"Bearer {hr_token}"},
        json={
            "done_tasks": "給与改定資料のレビューを実施",
            "issues": "特になし",
            "next_plan": "面談スケジュール調整",
            "report_date": "2026-12-02",
        },
    )
    assert res_hr.status_code == 201

    # STAFF sees only own report
    it_list = await client.get("/api/v1/nippou", headers={"Authorization": f"Bearer {it_token}"})
    assert it_list.status_code == 200
    assert len(it_list.json()) == 1
    assert it_list.json()[0]["user_id"] == str(it_staff.id)

    # MANAGER (HR) sees HR department reports (sato's), not IT's
    mgr_list = await client.get("/api/v1/nippou", headers={"Authorization": f"Bearer {mgr_token}"})
    assert mgr_list.status_code == 200
    assert len(mgr_list.json()) == 1
    assert mgr_list.json()[0]["user_id"] == str(hr_staff.id)

    # ADMIN sees all reports
    admin_list = await client.get(
        "/api/v1/nippou",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_list.status_code == 200
    assert len(admin_list.json()) == 2


@pytest.mark.asyncio
async def test_ticket_lifecycle_and_rbac_transitions(
    client: AsyncClient,
    demo_users: dict[str, User],
) -> None:
    admin = demo_users["admin"]
    it_staff = demo_users["it_staff"]
    hr_manager = demo_users["manager"]

    admin_token = create_access_token(str(admin.id), admin.role, admin.department)
    it_token = create_access_token(str(it_staff.id), it_staff.role, it_staff.department)
    mgr_token = create_access_token(str(hr_manager.id), hr_manager.role, hr_manager.department)

    create_res = await client.post(
        "/api/v1/tickets",
        headers={"Authorization": f"Bearer {it_token}"},
        json={
            "title": "[IT-VPN] WireGuardアクセス申請",
            "description": "新規端末用にVPNプロファイルを発行してください。",
            "priority": "HIGH",
            "target_department": "IT",
        },
    )
    assert create_res.status_code == 201
    ticket_id = create_res.json()["id"]
    assert create_res.json()["status"] == "OPEN"

    # STAFF cannot update ticket status
    staff_patch = await client.patch(
        f"/api/v1/tickets/{ticket_id}",
        headers={"Authorization": f"Bearer {it_token}"},
        json={"status": "IN_PROGRESS"},
    )
    assert staff_patch.status_code == 403

    # HR MANAGER cannot update IT ticket
    hr_mgr_patch = await client.patch(
        f"/api/v1/tickets/{ticket_id}",
        headers={"Authorization": f"Bearer {mgr_token}"},
        json={"status": "IN_PROGRESS"},
    )
    assert hr_mgr_patch.status_code == 403

    # Invalid transition OPEN -> RESOLVED directly
    skip_patch = await client.patch(
        f"/api/v1/tickets/{ticket_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "RESOLVED"},
    )
    assert skip_patch.status_code == 400

    # Valid transition OPEN -> IN_PROGRESS -> RESOLVED
    progress_patch = await client.patch(
        f"/api/v1/tickets/{ticket_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "IN_PROGRESS"},
    )
    assert progress_patch.status_code == 200
    assert progress_patch.json()["status"] == "IN_PROGRESS"

    resolve_patch = await client.patch(
        f"/api/v1/tickets/{ticket_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "RESOLVED"},
    )
    assert resolve_patch.status_code == 200
    assert resolve_patch.json()["status"] == "RESOLVED"

    # Re-opening a resolved ticket is disallowed
    reopen_patch = await client.patch(
        f"/api/v1/tickets/{ticket_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "OPEN"},
    )
    assert reopen_patch.status_code == 400
