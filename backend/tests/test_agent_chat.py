import json
import uuid
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.models.user import User
from app.services.retrieval import RetrievedChunk
from tests.conftest import FakeAsyncSession


def _parse_sse_events(body: str) -> list[tuple[str, Any]]:
    events: list[tuple[str, Any]] = []
    for raw_block in body.strip().split("\n\n"):
        if not raw_block.strip():
            continue
        event_name = ""
        data_line = ""
        for line in raw_block.splitlines():
            if line.startswith("event:"):
                event_name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_line = line.split(":", 1)[1].strip()
        events.append((event_name, json.loads(data_line)))
    return events


def _tool_call_chunk(
    call_id: str,
    name: str,
    arguments: dict[str, Any],
) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                delta=SimpleNamespace(
                    content=None,
                    tool_calls=[
                        SimpleNamespace(
                            index=0,
                            id=call_id,
                            function=SimpleNamespace(
                                name=name,
                                arguments=json.dumps(arguments, ensure_ascii=False),
                            ),
                        )
                    ],
                ),
                finish_reason="tool_calls",
            )
        ]
    )


def _text_chunks(text: str) -> list[SimpleNamespace]:
    mid = max(1, len(text) // 2)
    parts = [text[:mid], text[mid:]] if len(text) > 1 else [text]
    return [
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    delta=SimpleNamespace(content=part, tool_calls=None),
                    finish_reason=None,
                )
            ]
        )
        for part in parts
        if part
    ]


@pytest.mark.asyncio
async def test_agent_stream_executes_create_nippou_and_persists_db(
    client: AsyncClient,
    fake_db: FakeAsyncSession,
    demo_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    it_staff = demo_users["it_staff"]
    token = create_access_token(str(it_staff.id), it_staff.role, it_staff.department)

    round_counter = 0

    async def fake_stream(**kwargs: Any) -> AsyncIterator[SimpleNamespace]:
        nonlocal round_counter
        round_counter += 1
        if round_counter == 1:
            yield _tool_call_chunk(
                "call_nippou_1",
                "create_nippou",
                {
                    "done_tasks": "API認証とRAG検索テストの実装を完了",
                    "issues": "テスト環境のセットアップに時間がかかった",
                    "next_plan": "エージェント連携テストを実施予定",
                    "report_date": "2026-12-02",
                },
            )
        else:
            for chunk in _text_chunks("本日の日報を登録しました。お疲れ様でした！"):
                yield chunk

    monkeypatch.setattr("app.services.llm_client.llm_client.chat_completion_stream", fake_stream)

    res = await client.post(
        "/api/v1/chat/stream",
        headers={"Authorization": f"Bearer {token}"},
        json={"message": "今日はAPI認証とRAGテストを完了した。日報作成お願いします。"},
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse_events(res.text)
    event_names = [name for name, _ in events]
    assert event_names[0] == "status"
    assert event_names[1] == "tool_action"
    assert "token" in event_names
    assert event_names[-1] == "done"

    # Verify Nippou row inserted into DB
    assert len(fake_db.nippou_reports) == 1
    report = fake_db.nippou_reports[0]
    assert report.user_id == it_staff.id
    assert report.done_tasks == "API認証とRAG検索テストの実装を完了"
    assert str(report.report_date) == "2026-12-02"

    tool_event = next(data for name, data in events if name == "tool_action")
    assert tool_event["tool"] == "create_nippou"
    assert tool_event["record_id"] == str(report.id)

    # Verify chat session and both messages persisted
    assert len(fake_db.chat_sessions) == 1
    assert len(fake_db.chat_messages) == 2
    assert fake_db.chat_messages[0].role == "user"
    assert fake_db.chat_messages[1].role == "assistant"
    assert "本日の日報を登録しました" in fake_db.chat_messages[1].content


@pytest.mark.asyncio
async def test_agent_stream_executes_create_ticket_and_persists_db(
    client: AsyncClient,
    fake_db: FakeAsyncSession,
    demo_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    it_staff = demo_users["it_staff"]
    token = create_access_token(str(it_staff.id), it_staff.role, it_staff.department)

    round_counter = 0

    async def fake_stream(**kwargs: Any) -> AsyncIterator[SimpleNamespace]:
        nonlocal round_counter
        round_counter += 1
        if round_counter == 1:
            yield _tool_call_chunk(
                "call_ticket_1",
                "create_ticket",
                {
                    "title": "[IT-VPN] WireGuard設定依頼",
                    "description": "新PC用にVPNアクセス権限を申請します。",
                    "priority": "HIGH",
                    "target_department": "IT",
                },
            )
        else:
            for chunk in _text_chunks("IT部門宛に高優先度のチケットを起票しました。"):
                yield chunk

    monkeypatch.setattr("app.services.llm_client.llm_client.chat_completion_stream", fake_stream)

    res = await client.post(
        "/api/v1/chat/stream",
        headers={"Authorization": f"Bearer {token}"},
        json={"message": "新しいPCのVPN設定チケットを高優先度でITに起票して"},
    )
    assert res.status_code == 200

    events = _parse_sse_events(res.text)
    event_names = [name for name, _ in events]
    assert event_names[:2] == ["status", "tool_action"]
    assert event_names[-1] == "done"

    assert len(fake_db.tickets) == 1
    ticket = fake_db.tickets[0]
    assert ticket.created_by == it_staff.id
    assert ticket.priority == "HIGH"
    assert ticket.target_department == "IT"
    assert ticket.status == "OPEN"

    tool_event = next(data for name, data in events if name == "tool_action")
    assert tool_event["record_id"] == str(ticket.id)


@pytest.mark.asyncio
async def test_agent_stream_citations_and_chat_session_endpoints(
    client: AsyncClient,
    fake_db: FakeAsyncSession,
    demo_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    it_staff = demo_users["it_staff"]
    hr_staff = demo_users["hr_staff"]
    it_token = create_access_token(str(it_staff.id), it_staff.role, it_staff.department)
    hr_token = create_access_token(str(hr_staff.id), hr_staff.role, hr_staff.department)

    doc_id = uuid.uuid4()

    async def fake_hybrid_search(**kwargs: Any) -> list[RetrievedChunk]:
        return [
            RetrievedChunk(
                chunk_id=uuid.uuid4(),
                document_id=doc_id,
                document_title="情報セキュリティ・IT運用ガイドライン",
                page_number=1,
                content="VPN接続には多要素認証（MFA）を必須とする。",
                score=0.032787,
                department_scope="IT",
            )
        ]

    round_counter = 0

    async def fake_stream(**kwargs: Any) -> AsyncIterator[SimpleNamespace]:
        nonlocal round_counter
        round_counter += 1
        if round_counter == 1:
            yield _tool_call_chunk("call_search_1", "search_internal_docs", {"query": "VPN MFA"})
        else:
            answer = "VPN接続にはMFAが必須です [情報セキュリティ・IT運用ガイドライン - p.1]。"
            for chunk in _text_chunks(answer):
                yield chunk

    monkeypatch.setattr("app.services.agent.hybrid_search", fake_hybrid_search)
    monkeypatch.setattr("app.services.llm_client.llm_client.chat_completion_stream", fake_stream)

    stream_res = await client.post(
        "/api/v1/chat/stream",
        headers={"Authorization": f"Bearer {it_token}"},
        json={"message": "VPN接続の認証ルールを教えて"},
    )
    assert stream_res.status_code == 200
    events = _parse_sse_events(stream_res.text)
    event_names = [name for name, _ in events]
    assert event_names[:3] == ["status", "tool_action", "citation"]
    assert "token" in event_names
    assert event_names[-1] == "done"

    citation_payload = next(data for name, data in events if name == "citation")
    assert citation_payload[0]["document_title"] == "情報セキュリティ・IT運用ガイドライン"
    assert citation_payload[0]["page_number"] == 1

    done_payload = next(data for name, data in events if name == "done")
    session_id = done_payload["session_id"]

    # List sessions and messages
    sessions_res = await client.get(
        "/api/v1/chat/sessions",
        headers={"Authorization": f"Bearer {it_token}"},
    )
    assert sessions_res.status_code == 200
    assert len(sessions_res.json()) == 1

    msgs_res = await client.get(
        f"/api/v1/chat/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {it_token}"},
    )
    assert msgs_res.status_code == 200
    assert len(msgs_res.json()) == 2
    assert len(msgs_res.json()[1]["citations"]) == 1

    # Another user cannot read or delete this session
    forbidden_res = await client.get(
        f"/api/v1/chat/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert forbidden_res.status_code == 403

    # Owner can delete session
    del_res = await client.delete(
        f"/api/v1/chat/sessions/{session_id}",
        headers={"Authorization": f"Bearer {it_token}"},
    )
    assert del_res.status_code == 204
    assert len(fake_db.chat_sessions) == 0
    assert len(fake_db.chat_messages) == 0
