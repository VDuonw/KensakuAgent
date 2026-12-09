import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.chat import ChatMessage, ChatSession
from app.models.user import User
from app.schemas.chat import ChatMessageResponse, ChatSessionResponse, ChatStreamRequest
from app.services.agent import run_agent_stream

router = APIRouter(prefix="/chat", tags=["Chat"])


async def _get_owned_session(
    session_id: uuid.UUID,
    current_user: User,
    db: AsyncSession,
    allow_admin: bool = False,
) -> ChatSession:
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found",
        )
    if session.user_id != current_user.id and not (allow_admin and current_user.role == "ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this chat session",
        )
    return session


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def list_chat_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ChatSessionResponse]:
    """List chat sessions belonging to the current user.

    現在のユーザーに紐づくチャットセッション一覧を取得します。
    """
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.created_at.desc())
    )
    sessions = result.scalars().all()
    return [ChatSessionResponse.model_validate(s) for s in sessions]


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageResponse])
async def list_session_messages(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ChatMessageResponse]:
    """List messages inside an owned chat session in chronological order.

    指定したチャットセッション内のメッセージ履歴を時系列順で取得します。
    """
    session = await _get_owned_session(session_id, current_user, db)
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
    )
    messages = result.scalars().all()
    return [ChatMessageResponse.model_validate(m) for m in messages]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a chat session and cascade-delete all of its messages.

    チャットセッションと関連メッセージを削除します。
    """
    session = await _get_owned_session(session_id, current_user, db, allow_admin=True)
    await db.delete(session)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/stream")
async def stream_chat(
    payload: ChatStreamRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Send a chat message, run the tool-calling RAG agent, and stream SSE events.

    メッセージを送信し、ツール呼び出し対応RAGエージェントを実行してSSEで応答をストリーミング配信します。
    """
    if payload.session_id is not None:
        session = await _get_owned_session(payload.session_id, current_user, db)
    else:
        title = payload.message.strip()[:60] or "New Chat"
        session = ChatSession(user_id=current_user.id, title=title)
        db.add(session)
        await db.commit()
        await db.refresh(session)

    return StreamingResponse(
        run_agent_stream(
            db=db,
            user=current_user,
            session=session,
            user_message=payload.message.strip(),
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
