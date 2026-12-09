import uuid
from datetime import timedelta

import jwt
import pytest
from fastapi import APIRouter, Depends
from httpx import AsyncClient

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    require_roles,
    verify_password,
)
from app.main import app
from app.models.user import User
from app.seed import SAMPLE_DOCS_DIR, SAMPLE_DOCUMENTS, seed_data
from tests.conftest import FakeAsyncSession

rbac_probe_router = APIRouter(prefix="/api/v1/_test_rbac")


@rbac_probe_router.get("/admin-only")
async def admin_only_route(
    current_user: User = Depends(require_roles("ADMIN")),
) -> dict[str, str]:
    return {"email": current_user.email, "role": current_user.role}


@rbac_probe_router.get("/manager-or-admin")
async def manager_or_admin_route(
    current_user: User = Depends(require_roles("ADMIN", "MANAGER")),
) -> dict[str, str]:
    return {"email": current_user.email, "role": current_user.role}


app.include_router(rbac_probe_router)


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("Password123!")
    assert hashed != "Password123!"
    assert verify_password("Password123!", hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_create_and_decode() -> None:
    user_id = str(uuid.uuid4())
    token = create_access_token(subject=user_id, role="STAFF", department="IT")
    payload = decode_access_token(token)
    assert payload["sub"] == user_id
    assert payload["role"] == "STAFF"
    assert payload["department"] == "IT"


def test_jwt_expired_raises_401() -> None:
    token = create_access_token(
        subject=str(uuid.uuid4()),
        role="STAFF",
        department="IT",
        expires_delta=timedelta(minutes=-1),
    )
    with pytest.raises(Exception) as exc_info:
        decode_access_token(token)
    assert getattr(exc_info.value, "status_code", None) == 401


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "tanaka@demo.jp", "password": "Password123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["email"] == "tanaka@demo.jp"
    assert data["user"]["role"] == "STAFF"
    assert data["user"]["department"] == "IT"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "tanaka@demo.jp", "password": "WrongPassword!"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_unknown_user(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@demo.jp", "password": "Password123!"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_me_authenticated(client: AsyncClient, demo_users: dict[str, User]) -> None:
    admin = demo_users["admin"]
    token = create_access_token(
        subject=str(admin.id),
        role=admin.role,
        department=admin.department,
    )
    response = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "admin@demo.jp"
    assert data["role"] == "ADMIN"
    assert data["department"] == "GENERAL"


@pytest.mark.asyncio
async def test_get_me_unauthenticated(client: AsyncClient) -> None:
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_me_invalid_token_and_missing_user(client: AsyncClient) -> None:
    bad_token_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert bad_token_res.status_code == 401

    unknown_user_token = create_access_token(
        subject=str(uuid.uuid4()),
        role="STAFF",
        department="IT",
    )
    missing_user_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {unknown_user_token}"},
    )
    assert missing_user_res.status_code == 401

    no_sub_token = jwt.encode(
        {"role": "ADMIN"},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    no_sub_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {no_sub_token}"},
    )
    assert no_sub_res.status_code == 401


@pytest.mark.asyncio
async def test_require_roles_rbac_guards(client: AsyncClient, demo_users: dict[str, User]) -> None:
    admin = demo_users["admin"]
    staff = demo_users["it_staff"]
    manager = demo_users["manager"]

    admin_token = create_access_token(str(admin.id), admin.role, admin.department)
    staff_token = create_access_token(str(staff.id), staff.role, staff.department)
    manager_token = create_access_token(str(manager.id), manager.role, manager.department)

    # Unauthenticated -> 401
    assert (await client.get("/api/v1/_test_rbac/admin-only")).status_code == 401

    # STAFF -> 403 on admin-only and manager-or-admin
    assert (
        await client.get(
            "/api/v1/_test_rbac/admin-only",
            headers={"Authorization": f"Bearer {staff_token}"},
        )
    ).status_code == 403
    assert (
        await client.get(
            "/api/v1/_test_rbac/manager-or-admin",
            headers={"Authorization": f"Bearer {staff_token}"},
        )
    ).status_code == 403

    # MANAGER -> 403 on admin-only, 200 on manager-or-admin
    assert (
        await client.get(
            "/api/v1/_test_rbac/admin-only",
            headers={"Authorization": f"Bearer {manager_token}"},
        )
    ).status_code == 403
    assert (
        await client.get(
            "/api/v1/_test_rbac/manager-or-admin",
            headers={"Authorization": f"Bearer {manager_token}"},
        )
    ).status_code == 200

    # ADMIN -> 200 on both
    assert (
        await client.get(
            "/api/v1/_test_rbac/admin-only",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
    ).status_code == 200
    assert (
        await client.get(
            "/api/v1/_test_rbac/manager-or-admin",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
    ).status_code == 200


@pytest.mark.asyncio
async def test_seed_is_idempotent_and_sample_docs_exist() -> None:
    for doc in SAMPLE_DOCUMENTS:
        path = SAMPLE_DOCS_DIR / doc["filename"]
        assert path.is_file(), f"Missing sample doc: {path}"
        assert path.read_text(encoding="utf-8").strip()

    empty_session = FakeAsyncSession()
    first_run = await seed_data(empty_session)  # type: ignore[arg-type]
    assert first_run == {"created_users": 3, "created_documents": 4}
    assert empty_session.committed is True

    second_run = await seed_data(empty_session)  # type: ignore[arg-type]
    assert second_run == {"created_users": 0, "created_documents": 0}
