import json
import math
import uuid
from typing import Any

import pytest
from sqlalchemy.dialects import postgresql

from app.core.config import settings
from app.models.document import Document, DocumentChunk
from app.models.user import User
from app.seed import seed_data
from app.services.llm_client import llm_client
from app.services.retrieval import (
    ChunkCandidate,
    build_scope_filters,
    compute_rrf,
    hybrid_search,
)
from tests.conftest import FakeAsyncSession, FakeResult


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a)) or 1.0
    norm_b = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (norm_a * norm_b)


def _trigram_similarity(text: str, query: str) -> float:
    def trigrams(s: str) -> set[str]:
        padded = f"  {s} "
        return {padded[i : i + 3] for i in range(max(0, len(padded) - 2))}

    t1, t2 = trigrams(text), trigrams(query)
    if not t1 or not t2:
        return 0.0
    return len(t1 & t2) / len(t1 | t2)


class FakeRetrievalSession(FakeAsyncSession):
    """FakeAsyncSession that evaluates RBAC SQL filters + vector/trigram ranking."""

    async def execute(self, stmt: Any) -> FakeResult:
        stmt_text = str(stmt.compile(dialect=postgresql.dialect()))
        if "FROM document_chunks JOIN documents" not in stmt_text:
            return await super().execute(stmt)

        params = stmt.compile().params
        allowed_scopes = next(
            (val for key, val in params.items() if "department_scope" in key),
            None,
        )
        required_status = next(
            (val for key, val in params.items() if "status" in key),
            "INDEXED",
        )

        docs_by_id: dict[uuid.UUID, Document] = {d.id: d for d in self.documents}
        eligible: list[tuple[DocumentChunk, Document]] = []
        for chunk in self.chunks:
            doc = docs_by_id[chunk.document_id]
            if doc.status != required_status:
                continue
            if allowed_scopes is not None and doc.department_scope not in allowed_scopes:
                continue
            eligible.append((chunk, doc))

        if "<=>" in stmt_text:
            raw_vec = next(
                (val for key, val in params.items() if "embedding" in key),
                None,
            )
            if isinstance(raw_vec, str):
                query_vec = [float(x) for x in json.loads(raw_vec)]
            else:
                assert raw_vec is not None
                query_vec = [float(x) for x in raw_vec]
            eligible.sort(
                key=lambda pair: _cosine_similarity(
                    [float(x) for x in pair[0].embedding],
                    query_vec,
                ),
                reverse=True,
            )
        else:
            query_str = next(
                (
                    val
                    for key, val in params.items()
                    if isinstance(val, str)
                    and ("similarity" in key or "word_similarity" in key)
                ),
                "",
            )
            eligible = [
                pair
                for pair in eligible
                if _trigram_similarity(pair[0].content, query_str) > 0
                or query_str.lower() in pair[0].content.lower()
            ]
            eligible.sort(
                key=lambda pair: (
                    _trigram_similarity(pair[0].content, query_str)
                    + (0.5 if query_str.lower() in pair[0].content.lower() else 0.0)
                ),
                reverse=True,
            )

        rows = [
            (
                chunk.id,
                chunk.document_id,
                doc.title,
                chunk.page_number,
                chunk.content,
                doc.department_scope,
            )
            for chunk, doc in eligible[:20]
        ]
        return FakeResult(rows=rows)


def _make_candidate(doc_title: str, content: str, scope: str = "ALL") -> ChunkCandidate:
    return ChunkCandidate(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        document_title=doc_title,
        page_number=1,
        content=content,
        department_scope=scope,
    )


def test_compute_rrf_merges_rankings_accurately() -> None:
    c_both = _make_candidate("Doc A", "コアタイムは10:00〜15:00です")
    c_vec_only = _make_candidate("Doc B", "フレックスタイム制度")
    c_kw_only = _make_candidate("Doc C", "在宅勤務手当")

    results = compute_rrf(
        vector_hits=[c_vec_only, c_both],
        keyword_hits=[c_kw_only, c_both],
        k=60,
        top_k=2,
    )

    assert len(results) == 2
    # c_both is rank 2 in both lists: 1/62 + 1/62 = 2/62 > 1/61
    assert results[0].chunk_id == c_both.chunk_id
    assert results[0].score == pytest.approx(2.0 / 62.0)
    assert results[1].score == pytest.approx(1.0 / 61.0)


def test_build_scope_filters_enforces_department_sql_predicate(
    demo_users: dict[str, User],
) -> None:
    tanaka = demo_users["it_staff"]
    admin = demo_users["admin"]

    it_filters = build_scope_filters(tanaka)
    assert len(it_filters) == 2
    it_sql = " AND ".join(str(f.compile(dialect=postgresql.dialect())) for f in it_filters)
    assert "documents.status =" in it_sql
    assert "documents.department_scope IN" in it_sql

    admin_filters = build_scope_filters(admin)
    assert len(admin_filters) == 1


@pytest.mark.asyncio
async def test_rbac_isolation_it_staff_never_sees_hr_salary_grade(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "MOCK_LLM", True)
    session = FakeRetrievalSession()
    await seed_data(session, ingest=True)  # type: ignore[arg-type]

    tanaka = next(u for u in session.users if u.email == "tanaka@demo.jp")
    sato = next(u for u in session.users if u.email == "sato@demo.jp")
    admin = next(u for u in session.users if u.email == "admin@demo.jp")

    # Sanity check: MOCK_LLM embeds the HR query deterministically
    assert await llm_client.embed_texts(["G3 年収レンジ 賞与評価係数"])

    # IT staff querying HR salary bands MUST NOT receive any HR chunks
    it_results = await hybrid_search(
        session,  # type: ignore[arg-type]
        query="G3 年収レンジ 賞与評価係数",
        user=tanaka,
        top_k=5,
        mode="hybrid",
    )
    assert all(r.department_scope != "HR" for r in it_results)
    assert all("hr_salary_grade" not in r.document_title for r in it_results)
    assert all("880万円" not in r.content for r in it_results)

    # HR staff querying the exact same HR query DOES receive hr_salary_grade.md
    hr_results = await hybrid_search(
        session,  # type: ignore[arg-type]
        query="G3 年収レンジ 賞与評価係数",
        user=sato,
        top_k=5,
        mode="hybrid",
    )
    assert any(r.department_scope == "HR" for r in hr_results)
    assert any("880万円" in r.content for r in hr_results)

    # HR staff querying IT VPN guideline MUST NOT receive IT chunks
    hr_query_it = await hybrid_search(
        session,  # type: ignore[arg-type]
        query="WireGuard VPN CSIRT",
        user=sato,
        top_k=5,
        mode="hybrid",
    )
    assert all(r.department_scope != "IT" for r in hr_query_it)

    # ADMIN querying HR salary bands DOES receive HR chunks
    admin_results = await hybrid_search(
        session,  # type: ignore[arg-type]
        query="G3 年収レンジ 賞与評価係数",
        user=admin,
        top_k=5,
        mode="hybrid",
    )
    assert any(r.department_scope == "HR" for r in admin_results)
