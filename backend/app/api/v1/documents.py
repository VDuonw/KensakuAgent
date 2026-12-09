import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.document import Document
from app.models.user import User
from app.schemas.document import DocumentResponse
from app.services.ingestion import SUPPORTED_FILE_TYPES, run_ingestion_task

router = APIRouter(prefix="/documents", tags=["Documents"])

ALLOWED_SCOPES = {"ALL", "IT", "HR", "SALES"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    department_scope: str = Form(...),
    title: str | None = Form(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentResponse:
    """Upload a PDF/MD/TXT document and schedule background chunking & embedding.

    PDF/MD/TXTドキュメントをアップロードし、バックグラウンドでチャンク分割・ベクトル化を実行します。
    """
    scope = department_scope.strip().upper()
    if scope not in ALLOWED_SCOPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid department_scope. Must be one of {sorted(ALLOWED_SCOPES)}",
        )

    if current_user.role != "ADMIN" and scope != current_user.department:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Non-admin users can only upload documents to their own department",
        )

    filename = Path(file.filename or "untitled").name
    file_ext = Path(filename).suffix.lower().lstrip(".")
    if file_ext not in SUPPORTED_FILE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '.{file_ext}'. Allowed: pdf, md, txt, docx, xlsx",
        )

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )
    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File size exceeds 10MB limit",
        )

    doc_title = (title or Path(filename).stem).strip() or filename
    document = Document(
        title=doc_title,
        filename=filename,
        file_type=file_ext,
        department_scope=scope,
        status="PENDING",
        uploaded_by=current_user.id,
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)

    background_tasks.add_task(run_ingestion_task, document.id, file_bytes)
    return DocumentResponse.model_validate(document)


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DocumentResponse]:
    """List documents visible within the current user's department scope.

    現在のユーザーが閲覧可能な範囲（ALLおよび自部署）のドキュメント一覧を取得します。
    """
    stmt = select(Document).order_by(Document.created_at.desc())
    if current_user.role != "ADMIN":
        stmt = stmt.where(Document.department_scope.in_(["ALL", current_user.department]))

    result = await db.execute(stmt)
    docs = result.scalars().all()
    return [DocumentResponse.model_validate(doc) for doc in docs]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a document and cascade-delete all of its vector chunks.

    ドキュメントと関連するすべてのベクトルチャンクを削除します（管理者またはアップロード者のみ）。
    """
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    if current_user.role != "ADMIN" and document.uploaded_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an ADMIN or the uploader can delete this document",
        )

    await db.delete(document)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
