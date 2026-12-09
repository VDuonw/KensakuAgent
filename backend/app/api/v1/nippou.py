from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.business import NippouReport
from app.models.user import User
from app.schemas.business import NippouCreate, NippouResponse

router = APIRouter(prefix="/nippou", tags=["Nippou"])


@router.get("", response_model=list[NippouResponse])
async def list_nippou(
    report_date: date | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[NippouResponse]:
    """List Nippou daily reports scoped by role (STAFF: own, MANAGER: department, ADMIN: all).

    日報一覧を取得します（一般社員は自分のみ、マネージャーは自部署、管理者は全件）。
    """
    stmt = select(NippouReport).order_by(
        NippouReport.report_date.desc(),
        NippouReport.created_at.desc(),
    )

    if current_user.role == "MANAGER":
        stmt = stmt.join(User, NippouReport.user_id == User.id).where(
            User.department == current_user.department
        )
    elif current_user.role != "ADMIN":
        stmt = stmt.where(NippouReport.user_id == current_user.id)

    if report_date is not None:
        stmt = stmt.where(NippouReport.report_date == report_date)

    result = await db.execute(stmt)
    reports = result.scalars().all()
    return [NippouResponse.model_validate(report) for report in reports]


@router.post("", response_model=NippouResponse, status_code=status.HTTP_201_CREATED)
async def create_nippou(
    payload: NippouCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NippouResponse:
    """Create a Nippou daily report for the current user.

    現在ログイン中のユーザーの日報（日報レコード）を新規作成します。
    """
    report = NippouReport(
        user_id=current_user.id,
        report_date=payload.report_date or date.today(),
        done_tasks=payload.done_tasks.strip(),
        issues=payload.issues.strip(),
        next_plan=payload.next_plan.strip(),
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return NippouResponse.model_validate(report)
