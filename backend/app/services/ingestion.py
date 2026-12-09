import io
import logging
import uuid
from dataclasses import dataclass
from typing import Any

import openpyxl
import pymupdf
from docx import Document as DocxDocument
from docx.table import Table
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.document import Document, DocumentChunk
from app.services.llm_client import llm_client

logger = logging.getLogger(__name__)

SUPPORTED_FILE_TYPES = {"pdf", "md", "txt", "docx", "xlsx"}
DEFAULT_SEPARATORS = ["\n\n", "\n", "。", "．", ".", "！", "!", "？", "?", "、", " ", ""]
EMBEDDING_BATCH_SIZE = 64


@dataclass(slots=True)
class ChunkPayload:
    """In-memory representation of a text chunk prior to persistence."""

    chunk_index: int
    page_number: int
    content: str


def extract_pages(content: bytes, file_type: str) -> list[tuple[int, str]]:
    """Extract (page_number, text) pairs from PDF, Word, Excel, Markdown, or plain text bytes."""
    normalized_type = file_type.lower().lstrip(".")
    if normalized_type not in SUPPORTED_FILE_TYPES:
        raise ValueError(f"Unsupported file type: {file_type}")

    if normalized_type == "pdf":
        pages: list[tuple[int, str]] = []
        with pymupdf.open(stream=content, filetype="pdf") as pdf_doc:
            for page_num, page in enumerate(pdf_doc, start=1):
                text = page.get_text("text").strip()
                if text:
                    pages.append((page_num, text))
        return pages

    if normalized_type == "docx":
        doc = DocxDocument(io.BytesIO(content))
        blocks: list[str] = []
        for item in doc.iter_inner_content():
            if isinstance(item, Table):
                rows = [
                    " | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells)
                    for row in item.rows
                ]
                non_empty_rows = [r for r in rows if r.replace("|", "").strip()]
                if non_empty_rows:
                    blocks.append("\n".join(non_empty_rows))
            else:
                text = item.text.strip()
                if text:
                    blocks.append(text)
        combined = "\n\n".join(blocks).strip()
        return [(1, combined)] if combined else []

    if normalized_type == "xlsx":
        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            pages = []
            for sheet_idx, sheet in enumerate(wb.worksheets, start=1):
                rows: list[str] = []
                for row in sheet.iter_rows(values_only=True):
                    cells = [
                        "" if cell is None else str(cell).strip().replace("\n", " ")
                        for cell in row
                    ]
                    if any(cells):
                        while cells and not cells[-1]:
                            cells.pop()
                        rows.append(" | ".join(cells))
                if rows:
                    pages.append((sheet_idx, f"# Sheet: {sheet.title}\n" + "\n".join(rows)))
            return pages
        finally:
            wb.close()

    decoded = content.decode("utf-8", errors="replace").strip()
    return [(1, decoded)] if decoded else []


def _split_into_segments(
    text: str,
    separators: list[str],
    chunk_size: int,
) -> list[str]:
    """Recursively split text into segments no larger than chunk_size."""
    if len(text) <= chunk_size:
        return [text] if text else []

    for idx, sep in enumerate(separators):
        if sep == "":
            return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

        if sep not in text:
            continue

        raw_parts = text.split(sep)
        segments: list[str] = []
        remaining_seps = separators[idx + 1 :]
        for part_idx, part in enumerate(raw_parts):
            piece = part + sep if part_idx < len(raw_parts) - 1 else part
            if not piece:
                continue
            if len(piece) <= chunk_size:
                segments.append(piece)
            else:
                segments.extend(_split_into_segments(piece, remaining_seps, chunk_size))
        return segments

    return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]


def chunk_text(
    text: str,
    chunk_size: int = 500,
    chunk_overlap: int = 80,
) -> list[str]:
    """Split Japanese/English text into overlapping chunks respecting natural boundaries."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size")

    if len(cleaned) <= chunk_size:
        return [cleaned]

    segments = _split_into_segments(cleaned, DEFAULT_SEPARATORS, chunk_size)
    chunks: list[str] = []
    current = ""

    for seg in segments:
        if current and len(current) + len(seg) > chunk_size:
            emitted = current.strip()
            if emitted:
                chunks.append(emitted)
            if chunk_overlap > 0 and emitted:
                max_overlap = min(chunk_overlap, max(0, chunk_size - len(seg)))
                overlap = emitted[-max_overlap:] if max_overlap > 0 else ""
                current = overlap + seg
            else:
                current = seg
        else:
            current += seg

    final = current.strip()
    if final:
        chunks.append(final)

    return chunks


def chunk_pages(
    pages: list[tuple[int, str]],
    chunk_size: int = 500,
    chunk_overlap: int = 80,
) -> list[ChunkPayload]:
    """Chunk each extracted page while preserving page numbers and sequential indices."""
    payloads: list[ChunkPayload] = []
    chunk_index = 0
    for page_number, page_text in pages:
        for piece in chunk_text(page_text, chunk_size=chunk_size, chunk_overlap=chunk_overlap):
            payloads.append(
                ChunkPayload(
                    chunk_index=chunk_index,
                    page_number=page_number,
                    content=piece,
                )
            )
            chunk_index += 1
    return payloads


async def ingest_document(
    db: AsyncSession,
    document_id: uuid.UUID,
    file_bytes: bytes,
    chunk_size: int = 500,
    chunk_overlap: int = 80,
) -> Document:
    """Parse, chunk, embed, and store document chunks; update document status."""
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if document is None:
        raise ValueError(f"Document {document_id} not found")

    try:
        pages = extract_pages(file_bytes, document.file_type)
        chunk_payloads = chunk_pages(pages, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        if not chunk_payloads:
            raise ValueError("No extractable text found in document")

        embeddings: list[list[float]] = []
        texts = [item.content for item in chunk_payloads]
        for start in range(0, len(texts), EMBEDDING_BATCH_SIZE):
            batch = texts[start : start + EMBEDDING_BATCH_SIZE]
            embeddings.extend(await llm_client.embed_texts(batch))

        await db.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == document.id)
        )

        for payload, vector in zip(chunk_payloads, embeddings, strict=True):
            db.add(
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=payload.chunk_index,
                    page_number=payload.page_number,
                    content=payload.content,
                    embedding=vector,
                )
            )

        document.status = "INDEXED"
        document.chunk_count = len(chunk_payloads)
        document.error_message = None
        await db.commit()
        await db.refresh(document)
        return document
    except Exception as exc:
        await db.rollback()
        logger.exception("Ingestion failed for document %s", document_id)
        result = await db.execute(select(Document).where(Document.id == document_id))
        failed_doc = result.scalar_one_or_none()
        if failed_doc is not None:
            failed_doc.status = "FAILED"
            failed_doc.error_message = str(exc)[:1000]
            await db.commit()
            await db.refresh(failed_doc)
            return failed_doc
        raise


async def run_ingestion_task(document_id: uuid.UUID, file_bytes: bytes) -> dict[str, Any]:
    """Background task entry point that manages its own async DB session."""
    async with AsyncSessionLocal() as session:
        doc = await ingest_document(session, document_id, file_bytes)
        return {"document_id": str(doc.id), "status": doc.status, "chunk_count": doc.chunk_count}
