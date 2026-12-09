import io
import math

import openpyxl
import pymupdf
import pytest
from docx import Document as DocxDocument

from app.core.config import settings
from app.seed import seed_data
from app.services.ingestion import chunk_pages, chunk_text, extract_pages
from app.services.llm_client import llm_client
from tests.conftest import FakeAsyncSession


def _build_two_page_pdf() -> bytes:
    doc = pymupdf.open()
    page1 = doc.new_page()
    page1.insert_text((72, 72), "Page One: Attendance Policy and Core Time 10:00-15:00.")
    page2 = doc.new_page()
    page2.insert_text((72, 72), "Page Two: Business Trip Daily Allowance 2500 JPY.")
    return doc.tobytes()


def test_docx_extraction_includes_paragraphs_and_tables() -> None:
    doc = DocxDocument()
    doc.add_paragraph("社内リモートワーク規程")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "手当"
    table.cell(0, 1).text = "金額"
    table.cell(1, 0).text = "在宅勤務手当"
    table.cell(1, 1).text = "5,000円/月"
    buf = io.BytesIO()
    doc.save(buf)

    pages = extract_pages(buf.getvalue(), "docx")
    assert len(pages) == 1
    assert pages[0][0] == 1
    assert "社内リモートワーク規程" in pages[0][1]
    assert "在宅勤務手当 | 5,000円/月" in pages[0][1]


def test_xlsx_extraction_preserves_sheets_as_pages() -> None:
    wb = openpyxl.Workbook()
    ws1 = wb.active
    assert ws1 is not None
    ws1.title = "給与テーブル"
    ws1.append(["グレード", "理論年収"])
    ws1.append(["G3", "680万円〜880万円"])
    ws2 = wb.create_sheet("経費上限")
    ws2.append(["項目", "上限"])
    ws2.append(["宿泊費", 15000])
    buf = io.BytesIO()
    wb.save(buf)

    pages = extract_pages(buf.getvalue(), "xlsx")
    assert len(pages) == 2
    assert pages[0][0] == 1
    assert "# Sheet: 給与テーブル" in pages[0][1]
    assert "G3 | 680万円〜880万円" in pages[0][1]
    assert pages[1][0] == 2
    assert "# Sheet: 経費上限" in pages[1][1]
    assert "宿泊費 | 15000" in pages[1][1]


def test_pdf_extraction_and_chunking_preserve_page_numbers() -> None:
    pdf_bytes = _build_two_page_pdf()
    pages = extract_pages(pdf_bytes, "pdf")
    assert len(pages) == 2
    assert pages[0][0] == 1
    assert pages[1][0] == 2

    chunks = chunk_pages(pages, chunk_size=500, chunk_overlap=80)
    assert len(chunks) == 2
    assert chunks[0].page_number == 1
    assert chunks[0].chunk_index == 0
    assert "Page One" in chunks[0].content
    assert chunks[1].page_number == 2
    assert chunks[1].chunk_index == 1
    assert "Page Two" in chunks[1].content


def test_japanese_recursive_chunker_overlap_and_size() -> None:
    sentence = "全社員はフレックスタイム制の対象であり、コアタイムは十時から十五時までです。"
    long_text = (sentence * 25) + "\n\n" + ("出張精算は帰社後七営業日以内に申請します。" * 10)

    chunks = chunk_text(long_text, chunk_size=500, chunk_overlap=80)
    assert len(chunks) >= 3
    for chunk in chunks:
        assert len(chunk) <= 500

    # Verify consecutive chunks share overlap characters from the tail of the previous chunk
    for prev, curr in zip(chunks, chunks[1:], strict=False):
        tail_fragment = prev[-20:]
        assert tail_fragment in curr


@pytest.mark.asyncio
async def test_mock_llm_embeddings_and_stream(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "MOCK_LLM", True)

    vectors = await llm_client.embed_texts(["勤怠規程", "勤怠規程", "VPN設定"])
    assert len(vectors) == 3
    assert all(len(v) == settings.EMBEDDING_DIM for v in vectors)
    assert vectors[0] == vectors[1]
    assert vectors[0] != vectors[2]

    norm = math.sqrt(sum(x * x for x in vectors[0]))
    assert pytest.approx(norm, rel=1e-5) == 1.0

    collected = []
    async for chunk in llm_client.chat_completion_stream(
        messages=[{"role": "user", "content": "有給休暇について教えて"}]
    ):
        delta = chunk.choices[0].delta.content
        if delta:
            collected.append(delta)
    assert "有給休暇について教えて" in "".join(collected)


@pytest.mark.asyncio
async def test_seed_with_ingest_indexes_sample_docs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "MOCK_LLM", True)
    session = FakeAsyncSession()

    summary = await seed_data(session, ingest=True)  # type: ignore[arg-type]
    assert summary["created_users"] == 3
    assert summary["created_documents"] == 4
    assert summary["ingested_documents"] == 4
    assert len(session.documents) == 4
    assert all(doc.status == "INDEXED" for doc in session.documents)
    assert all(doc.chunk_count > 0 for doc in session.documents)
    assert len(session.chunks) == sum(doc.chunk_count for doc in session.documents)

    # Re-running with --ingest should be idempotent
    second = await seed_data(session, ingest=True)  # type: ignore[arg-type]
    assert second == {"created_users": 0, "created_documents": 0, "ingested_documents": 0}
