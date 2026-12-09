import json
import uuid
from collections.abc import AsyncIterator
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.business import NippouReport, Ticket
from app.models.chat import ChatMessage, ChatSession
from app.models.user import User
from app.services.llm_client import llm_client
from app.services.retrieval import hybrid_search

MAX_TOOL_ROUNDS = 3
HISTORY_LIMIT = 10

AGENT_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_internal_docs",
            "description": (
                "Search internal company documents using RBAC-scoped Hybrid RAG. "
                "Always call this before answering company policy, HR, IT, or expense questions."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query in Japanese or English.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_nippou",
            "description": (
                "Create and save a daily business report (日報 / Nippou) for the current user."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "done_tasks": {
                        "type": "string",
                        "description": "Summary of tasks completed today.",
                    },
                    "issues": {
                        "type": "string",
                        "description": (
                            "Blockers, issues, or challenges encountered (empty if none)."
                        ),
                    },
                    "next_plan": {
                        "type": "string",
                        "description": "Planned tasks for the next working day.",
                    },
                    "report_date": {
                        "type": ["string", "null"],
                        "description": "Optional ISO date (YYYY-MM-DD); defaults to today.",
                    },
                },
                "required": ["done_tasks", "issues", "next_plan"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": (
                "Create an internal support or request ticket routed to a target department."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "Concise ticket subject.",
                    },
                    "description": {
                        "type": "string",
                        "description": "Detailed request or issue description.",
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["LOW", "MEDIUM", "HIGH"],
                        "description": "Ticket urgency level.",
                    },
                    "target_department": {
                        "type": "string",
                        "enum": ["IT", "HR", "SALES", "GENERAL"],
                        "description": "Department responsible for handling the ticket.",
                    },
                },
                "required": ["title", "description", "priority", "target_department"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_my_records",
            "description": (
                "Retrieve recent Nippou reports or support tickets for the current user."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "record_type": {
                        "type": "string",
                        "enum": ["nippou", "tickets"],
                        "description": "Which type of personal records to list.",
                    }
                },
                "required": ["record_type"],
            },
        },
    },
]

TOOL_STATUS_MESSAGES = {
    "search_internal_docs": "Searching internal docs...",
    "create_nippou": "Creating Nippou...",
    "create_ticket": "Creating Ticket...",
    "get_my_records": "Fetching your records...",
}


def format_sse(event: str, data: Any) -> str:
    """Format a Server-Sent Event frame with JSON-encoded data."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def build_system_prompt(user: User) -> str:
    """Build the system instruction prompt scoped to the current user context."""
    today_iso = date.today().isoformat()
    return (
        "You are KensakuAgent (社内ナレッジ検索・業務AIエージェント), an enterprise AI assistant.\n"
        f"Current User: {user.full_name} (Role: {user.role}, Department: {user.department})\n"
        f"Today's Date: {today_iso}\n\n"
        "Strict Rules:\n"
        "1. Respond in the same language as the user's message (Japanese or English).\n"
        "2. ALWAYS call `search_internal_docs` before answering any company policy, HR, IT, "
        "expense, or internal procedure question.\n"
        "3. Cite sources inline using `[Document Title - p.X]` matching the returned chunks. "
        "If `search_internal_docs` returns no relevant information, clearly state that no matching "
        "information was found in the internal documents accessible to the user. Never fabricate.\n"
        "4. When the user describes today's work and asks to log a report (日報作成), call "
        "`create_nippou`.\n"
        "5. When the user asks to submit an IT/HR/internal request or report an issue, call "
        "`create_ticket`.\n"
        "6. When the user asks to check their past reports or tickets, call `get_my_records`."
    )


async def _execute_tool(
    tool_name: str,
    args: dict[str, Any],
    db: AsyncSession,
    user: User,
) -> tuple[dict[str, Any], list[dict[str, Any]], str | None]:
    """Execute one agent tool call and return (result_dict, new_citations, record_id)."""
    if tool_name == "search_internal_docs":
        query = str(args.get("query", "")).strip()
        chunks = await hybrid_search(db=db, query=query, user=user, top_k=5, mode="hybrid")
        citations = [
            {
                "document_id": str(c.document_id),
                "document_title": c.document_title,
                "page_number": c.page_number,
                "snippet": c.content,
                "score": round(c.score, 6),
            }
            for c in chunks
        ]
        return {"results": citations, "count": len(citations)}, citations, None

    if tool_name == "create_nippou":
        raw_date = args.get("report_date")
        parsed_date = date.today()
        if raw_date:
            try:
                parsed_date = date.fromisoformat(str(raw_date))
            except ValueError:
                return (
                    {"status": "error", "error": f"Invalid report_date format: {raw_date}"},
                    [],
                    None,
                )

        report = NippouReport(
            user_id=user.id,
            report_date=parsed_date,
            done_tasks=str(args.get("done_tasks", "")).strip(),
            issues=str(args.get("issues", "")).strip(),
            next_plan=str(args.get("next_plan", "")).strip(),
        )
        db.add(report)
        await db.commit()
        await db.refresh(report)
        record_id = str(report.id)
        return (
            {
                "status": "created",
                "nippou_id": record_id,
                "report_date": report.report_date.isoformat(),
            },
            [],
            record_id,
        )

    if tool_name == "create_ticket":
        priority = str(args.get("priority", "MEDIUM")).upper()
        if priority not in {"LOW", "MEDIUM", "HIGH"}:
            priority = "MEDIUM"
        target_dept = str(args.get("target_department", "IT")).upper()
        if target_dept not in {"IT", "HR", "SALES", "GENERAL"}:
            target_dept = "GENERAL"

        ticket = Ticket(
            created_by=user.id,
            title=str(args.get("title", "")).strip()[:255],
            description=str(args.get("description", "")).strip(),
            priority=priority,
            target_department=target_dept,
            status="OPEN",
        )
        db.add(ticket)
        await db.commit()
        await db.refresh(ticket)
        record_id = str(ticket.id)
        return (
            {
                "status": "created",
                "ticket_id": record_id,
                "title": ticket.title,
                "priority": ticket.priority,
                "target_department": ticket.target_department,
                "ticket_status": ticket.status,
            },
            [],
            record_id,
        )

    if tool_name == "get_my_records":
        record_type = str(args.get("record_type", "nippou")).lower()
        if record_type == "tickets":
            res = await db.execute(
                select(Ticket)
                .where(Ticket.created_by == user.id)
                .order_by(Ticket.created_at.desc())
                .limit(10)
            )
            tickets = res.scalars().all()
            return (
                {
                    "record_type": "tickets",
                    "records": [
                        {
                            "id": str(t.id),
                            "title": t.title,
                            "priority": t.priority,
                            "target_department": t.target_department,
                            "status": t.status,
                            "created_at": t.created_at.isoformat(),
                        }
                        for t in tickets
                    ],
                },
                [],
                None,
            )

        res = await db.execute(
            select(NippouReport)
            .where(NippouReport.user_id == user.id)
            .order_by(NippouReport.report_date.desc(), NippouReport.created_at.desc())
            .limit(10)
        )
        reports = res.scalars().all()
        return (
            {
                "record_type": "nippou",
                "records": [
                    {
                        "id": str(r.id),
                        "report_date": r.report_date.isoformat(),
                        "done_tasks": r.done_tasks,
                        "issues": r.issues,
                        "next_plan": r.next_plan,
                    }
                    for r in reports
                ],
            },
            [],
            None,
        )

    return {"status": "error", "error": f"Unknown tool: {tool_name}"}, [], None


async def _run_completion_round(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
) -> AsyncIterator[tuple[str, Any]]:
    """Stream one LLM round, yielding ('token', str) and ending with ('round_end', dict)."""
    content_parts: list[str] = []
    tool_calls_acc: dict[int, dict[str, Any]] = {}

    stream = llm_client.chat_completion_stream(
        messages=messages,
        tools=tools,
        tool_choice="auto" if tools else None,
    )
    async for chunk in stream:
        if not getattr(chunk, "choices", None):
            continue
        delta = chunk.choices[0].delta
        text_delta = getattr(delta, "content", None)
        if text_delta:
            content_parts.append(text_delta)
            yield ("token", text_delta)

        tc_deltas = getattr(delta, "tool_calls", None)
        if tc_deltas:
            for tc in tc_deltas:
                idx = getattr(tc, "index", 0)
                entry = tool_calls_acc.setdefault(
                    idx,
                    {"id": "", "name": "", "arguments": ""},
                )
                if getattr(tc, "id", None):
                    entry["id"] = tc.id
                extra = getattr(tc, "extra_content", None) or (
                    tc.model_extra.get("extra_content")
                    if isinstance(getattr(tc, "model_extra", None), dict)
                    else None
                )
                if extra is not None:
                    entry["extra_content"] = extra
                func = getattr(tc, "function", None)
                if func is not None:
                    if getattr(func, "name", None):
                        entry["name"] += func.name
                    if getattr(func, "arguments", None):
                        entry["arguments"] += func.arguments

    ordered_calls = [
        {
            "id": tool_calls_acc[idx]["id"] or f"call_{uuid.uuid4().hex[:8]}",
            "type": "function",
            "function": {
                "name": tool_calls_acc[idx]["name"],
                "arguments": tool_calls_acc[idx]["arguments"] or "{}",
            },
            **(
                {"extra_content": tool_calls_acc[idx]["extra_content"]}
                if "extra_content" in tool_calls_acc[idx]
                else {}
            ),
        }
        for idx in sorted(tool_calls_acc.keys())
    ]
    yield (
        "round_end",
        {"content": "".join(content_parts), "tool_calls": ordered_calls},
    )


async def run_agent_stream(
    db: AsyncSession,
    user: User,
    session: ChatSession,
    user_message: str,
) -> AsyncIterator[str]:
    """Run multi-step tool-calling RAG agent, persist chat messages, and stream SSE events."""
    history_res = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
    )
    prior_messages = history_res.scalars().all()[-HISTORY_LIMIT:]

    user_msg = ChatMessage(
        session_id=session.id,
        role="user",
        content=user_message,
        citations=[],
        tool_actions=[],
    )
    db.add(user_msg)
    await db.commit()

    conversation: list[dict[str, Any]] = [
        {"role": "system", "content": build_system_prompt(user)},
        *[{"role": m.role, "content": m.content} for m in prior_messages],
        {"role": "user", "content": user_message},
    ]

    all_citations: list[dict[str, Any]] = []
    seen_citation_keys: set[tuple[str, int, str]] = set()
    all_tool_actions: list[dict[str, Any]] = []
    assistant_parts: list[str] = []

    for round_idx in range(MAX_TOOL_ROUNDS + 1):
        tools_for_round = AGENT_TOOLS if round_idx < MAX_TOOL_ROUNDS else None
        round_result: dict[str, Any] = {"content": "", "tool_calls": []}

        async for kind, payload in _run_completion_round(conversation, tools_for_round):
            if kind == "token":
                assistant_parts.append(payload)
                yield format_sse("token", {"token": payload})
            elif kind == "round_end":
                round_result = payload

        tool_calls = round_result["tool_calls"]
        if not tool_calls:
            break

        conversation.append(
            {
                "role": "assistant",
                "content": round_result["content"] or None,
                "tool_calls": tool_calls,
            }
        )

        for tc in tool_calls:
            tool_name = tc["function"]["name"]
            raw_args = tc["function"]["arguments"]
            status_text = TOOL_STATUS_MESSAGES.get(tool_name, f"Running {tool_name}...")
            yield format_sse("status", {"message": status_text})

            try:
                parsed_args = json.loads(raw_args) if raw_args else {}
            except json.JSONDecodeError:
                parsed_args = {}

            tool_result, new_citations, record_id = await _execute_tool(
                tool_name=tool_name,
                args=parsed_args,
                db=db,
                user=user,
            )

            action_entry = {
                "tool": tool_name,
                "arguments": parsed_args,
                "record_id": record_id,
                "result": tool_result,
            }
            all_tool_actions.append(action_entry)
            yield format_sse("tool_action", action_entry)

            if new_citations:
                for cit in new_citations:
                    key = (cit["document_id"], cit["page_number"], cit["snippet"])
                    if key not in seen_citation_keys:
                        seen_citation_keys.add(key)
                        all_citations.append(cit)
                yield format_sse("citation", all_citations)

            conversation.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(tool_result, ensure_ascii=False),
                }
            )

    final_content = "".join(assistant_parts)
    assistant_msg = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=final_content,
        citations=all_citations,
        tool_actions=all_tool_actions,
    )
    db.add(assistant_msg)
    await db.commit()
    await db.refresh(assistant_msg)

    yield format_sse(
        "done",
        {
            "session_id": str(session.id),
            "message_id": str(assistant_msg.id),
        },
    )
