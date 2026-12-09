import argparse
import asyncio
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.document import Document
from app.models.user import User
from app.services.ingestion import ingest_document

SAMPLE_DOCS_DIR = Path(__file__).resolve().parent.parent / "sample_docs"

DEMO_USERS = [
    {
        "email": "admin@demo.jp",
        "password": "Password123!",
        "full_name": "管理者 太郎 (Admin)",
        "role": "ADMIN",
        "department": "GENERAL",
    },
    {
        "email": "tanaka@demo.jp",
        "password": "Password123!",
        "full_name": "田中 健太 (IT Staff)",
        "role": "STAFF",
        "department": "IT",
    },
    {
        "email": "sato@demo.jp",
        "password": "Password123!",
        "full_name": "佐藤 美咲 (HR Staff)",
        "role": "STAFF",
        "department": "HR",
    },
]

SAMPLE_DOCUMENTS = [
    {
        "title": "勤怠・在宅勤務・有給休暇規程",
        "filename": "kintai_policy.md",
        "file_type": "md",
        "department_scope": "ALL",
    },
    {
        "title": "出張旅費・経費精算マニュアル",
        "filename": "expense_manual.md",
        "file_type": "md",
        "department_scope": "ALL",
    },
    {
        "title": "情報セキュリティ・IT運用ガイドライン",
        "filename": "it_security_guideline.md",
        "file_type": "md",
        "department_scope": "IT",
    },
    {
        "title": "人事給与グレード・賞与評価基準",
        "filename": "hr_salary_grade.md",
        "file_type": "md",
        "department_scope": "HR",
    },
]


async def seed_data(session: AsyncSession, ingest: bool = False) -> dict[str, int]:
    """Idempotently seed demo users, register sample docs, and optionally ingest them."""
    created_users = 0
    users_by_email: dict[str, User] = {}

    for user_spec in DEMO_USERS:
        result = await session.execute(select(User).where(User.email == user_spec["email"]))
        user = result.scalar_one_or_none()
        if user is None:
            user = User(
                email=user_spec["email"],
                password_hash=hash_password(user_spec["password"]),
                full_name=user_spec["full_name"],
                role=user_spec["role"],
                department=user_spec["department"],
            )
            session.add(user)
            await session.flush()
            created_users += 1
        users_by_email[user_spec["email"]] = user

    admin_user = users_by_email["admin@demo.jp"]
    created_docs = 0
    seeded_docs: list[tuple[Document, Path]] = []

    for doc_spec in SAMPLE_DOCUMENTS:
        sample_path = SAMPLE_DOCS_DIR / doc_spec["filename"]
        if not sample_path.is_file():
            raise FileNotFoundError(f"Missing sample document: {sample_path}")

        result = await session.execute(
            select(Document).where(Document.filename == doc_spec["filename"])
        )
        doc = result.scalar_one_or_none()
        if doc is None:
            doc = Document(
                title=doc_spec["title"],
                filename=doc_spec["filename"],
                file_type=doc_spec["file_type"],
                department_scope=doc_spec["department_scope"],
                status="PENDING",
                uploaded_by=admin_user.id,
            )
            session.add(doc)
            await session.flush()
            created_docs += 1
        seeded_docs.append((doc, sample_path))

    await session.commit()

    ingested_docs = 0
    if ingest:
        pending_docs = [
            (doc.id, sample_path)
            for doc, sample_path in seeded_docs
            if doc.status != "INDEXED" or doc.chunk_count == 0
        ]
        for doc_id, sample_path in pending_docs:
            result_doc = await ingest_document(session, doc_id, sample_path.read_bytes())
            if result_doc.status == "INDEXED":
                ingested_docs += 1

    summary = {"created_users": created_users, "created_documents": created_docs}
    if ingest:
        summary["ingested_documents"] = ingested_docs
    return summary


async def main(ingest: bool = False) -> None:
    async with AsyncSessionLocal() as session:
        summary = await seed_data(session, ingest=ingest)
        msg = (
            f"Seed complete: {summary['created_users']} users created, "
            f"{summary['created_documents']} documents registered."
        )
        if ingest:
            msg += f" {summary.get('ingested_documents', 0)} documents indexed."
        print(msg)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed KensakuAgent demo users and sample docs.")
    parser.add_argument(
        "--ingest",
        action="store_true",
        help="Also chunk, embed, and index the 4 sample Japanese documents.",
    )
    args = parser.parse_args()
    asyncio.run(main(ingest=args.ingest))
