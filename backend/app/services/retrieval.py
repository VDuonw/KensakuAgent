import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentChunk
from app.models.user import User
from app.services.llm_client import llm_client

CANDIDATE_LIMIT = 20
RRF_K = 60


@dataclass(slots=True)
class ChunkCandidate:
    """Candidate chunk returned by vector or keyword search prior to fusion."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    page_number: int
    content: str
    department_scope: str


@dataclass(slots=True)
class RetrievedChunk:
    """Fused search result chunk with RRF relevance score."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    page_number: int
    content: str
    score: float
    department_scope: str


def build_scope_filters(user: User) -> list[object]:
    """Build mandatory SQL RBAC predicates for document retrieval."""
    filters: list[object] = [Document.status == "INDEXED"]
    if user.role != "ADMIN":
        filters.append(Document.department_scope.in_(["ALL", user.department]))
    return filters


def compute_rrf(
    vector_hits: Sequence[ChunkCandidate],
    keyword_hits: Sequence[ChunkCandidate],
    k: int = RRF_K,
    top_k: int = 5,
) -> list[RetrievedChunk]:
    """Merge vector and keyword rankings using Reciprocal Rank Fusion."""
    scores: dict[uuid.UUID, float] = {}
    candidates_by_id: dict[uuid.UUID, ChunkCandidate] = {}

    for rank, hit in enumerate(vector_hits, start=1):
        candidates_by_id[hit.chunk_id] = hit
        scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + rank)

    for rank, hit in enumerate(keyword_hits, start=1):
        candidates_by_id.setdefault(hit.chunk_id, hit)
        scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + rank)

    ranked_ids = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)[:top_k]
    return [
        RetrievedChunk(
            chunk_id=cid,
            document_id=candidates_by_id[cid].document_id,
            document_title=candidates_by_id[cid].document_title,
            page_number=candidates_by_id[cid].page_number,
            content=candidates_by_id[cid].content,
            score=scores[cid],
            department_scope=candidates_by_id[cid].department_scope,
        )
        for cid in ranked_ids
    ]


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def hybrid_search(
    db: AsyncSession,
    query: str,
    user: User,
    top_k: int = 5,
    mode: str = "hybrid",
) -> list[RetrievedChunk]:
    """Execute RBAC-scoped Hybrid RAG retrieval combining pgvector and pg_trgm via RRF."""
    cleaned_query = query.strip()
    if not cleaned_query or top_k <= 0:
        return []
    if mode not in {"hybrid", "vector", "keyword"}:
        raise ValueError(f"Unsupported retrieval mode: {mode}")

    scope_filters = build_scope_filters(user)
    vector_hits: list[ChunkCandidate] = []
    keyword_hits: list[ChunkCandidate] = []

    if mode in {"hybrid", "vector"}:
        query_vec = (await llm_client.embed_texts([cleaned_query]))[0]
        vec_stmt = (
            select(
                DocumentChunk.id,
                DocumentChunk.document_id,
                Document.title,
                DocumentChunk.page_number,
                DocumentChunk.content,
                Document.department_scope,
            )
            .join(Document, DocumentChunk.document_id == Document.id)
            .where(*scope_filters)
            .order_by(DocumentChunk.embedding.cosine_distance(query_vec).asc())
            .limit(CANDIDATE_LIMIT)
        )
        vec_rows = (await db.execute(vec_stmt)).all()
        vector_hits = [
            ChunkCandidate(
                chunk_id=row[0],
                document_id=row[1],
                document_title=row[2],
                page_number=row[3],
                content=row[4],
                department_scope=row[5],
            )
            for row in vec_rows
        ]

    if mode in {"hybrid", "keyword"}:
        escaped = _escape_like(cleaned_query)
        like_pattern = f"%{escaped}%"
        trgm_score = func.greatest(
            func.similarity(DocumentChunk.content, cleaned_query),
            func.word_similarity(cleaned_query, DocumentChunk.content),
        )
        ilike_boost = case(
            (DocumentChunk.content.ilike(like_pattern, escape="\\"), 0.5),
            else_=0.0,
        )
        kw_stmt = (
            select(
                DocumentChunk.id,
                DocumentChunk.document_id,
                Document.title,
                DocumentChunk.page_number,
                DocumentChunk.content,
                Document.department_scope,
            )
            .join(Document, DocumentChunk.document_id == Document.id)
            .where(
                *scope_filters,
                (trgm_score > 0) | DocumentChunk.content.ilike(like_pattern, escape="\\"),
            )
            .order_by((trgm_score + ilike_boost).desc())
            .limit(CANDIDATE_LIMIT)
        )
        kw_rows = (await db.execute(kw_stmt)).all()
        keyword_hits = [
            ChunkCandidate(
                chunk_id=row[0],
                document_id=row[1],
                document_title=row[2],
                page_number=row[3],
                content=row[4],
                department_scope=row[5],
            )
            for row in kw_rows
        ]

    return compute_rrf(vector_hits, keyword_hits, k=RRF_K, top_k=top_k)
