import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.business import Ticket
from app.models.user import User
from app.schemas.business import TicketCreate, TicketResponse, TicketStatusUpdate

router = APIRouter(prefix="/tickets", tags=["Tickets"])

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "OPEN": {"IN_PROGRESS"},
    "IN_PROGRESS": {"RESOLVED"},
    "RESOLVED": set(),
}


@router.get("", response_model=list[TicketResponse])
async def list_tickets(
    ticket_status: str | None = Query(None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[TicketResponse]:
    """List support tickets visible to the current user based on role and department.

    現在のユーザーの権限と部署に応じた社内チケット一覧を取得します。
    """
    stmt = select(Ticket).order_by(Ticket.created_at.desc())

    if current_user.role == "MANAGER":
        stmt = stmt.where(
            or_(
                Ticket.target_department == current_user.department,
                Ticket.created_by == current_user.id,
            )
        )
    elif current_user.role != "ADMIN":
        stmt = stmt.where(Ticket.created_by == current_user.id)

    if ticket_status is not None:
        stmt = stmt.where(Ticket.status == ticket_status.upper())

    result = await db.execute(stmt)
    tickets = result.scalars().all()
    return [TicketResponse.model_validate(ticket) for ticket in tickets]


@router.post("", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    payload: TicketCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TicketResponse:
    """Create a new internal support ticket.

    新規社内サポートチケットを作成します。
    """
    ticket = Ticket(
        created_by=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        target_department=payload.target_department,
        status="OPEN",
    )
    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)
    return TicketResponse.model_validate(ticket)


@router.patch("/{ticket_id}", response_model=TicketResponse)
async def update_ticket_status(
    ticket_id: uuid.UUID,
    payload: TicketStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TicketResponse:
    """Transition a ticket status (OPEN -> IN_PROGRESS -> RESOLVED) for ADMIN or MANAGER.

    チケットのステータスを更新します（OPEN -> IN_PROGRESS -> RESOLVED、管理者/マネージャーのみ）。
    """
    if current_user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only ADMIN or MANAGER can update ticket status",
        )

    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found",
        )

    if (
        current_user.role == "MANAGER"
        and ticket.target_department != current_user.department
        and ticket.created_by != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managers can only update tickets targeting their own department",
        )

    allowed_next = ALLOWED_TRANSITIONS.get(ticket.status, set())
    if payload.status not in allowed_next:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from {ticket.status} to {payload.status}",
        )

    ticket.status = payload.status
    await db.commit()
    await db.refresh(ticket)
    return TicketResponse.model_validate(ticket)
