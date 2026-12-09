# KensakuAgent Architecture / システムアーキテクチャ

## 1. System Architecture / 全体構成図

```mermaid
flowchart TB
    User["User Browser (JA/EN)"] --> FE["Frontend: Next.js 15 (App Router, TS, Tailwind)"]
    FE -->|"REST API + JWT (HS256) / SSE Stream"| BE["Backend: FastAPI (Python 3.12 Async)"]

    subgraph BE_MODULES["Backend Modules"]
        Auth["Auth & RBAC Guard\n(PyJWT + bcrypt)"]
        Ingest["Ingestion Worker\n(PyMuPDF + JA/EN Chunker)"]
        Retrieval["Hybrid RAG Retriever\n(pgvector + pg_trgm + RRF)"]
        Agent["Tool-Calling Agent\n(4 Tools + SSE Generator)"]
    end

    BE --> Auth
    BE --> Ingest
    BE --> Retrieval
    BE --> Agent

    Ingest -->|"Async SQLAlchemy"| DB[("PostgreSQL 16\npgvector HNSW + pg_trgm GIN")]
    Retrieval -->|"SQL RBAC Filter + Vector/Trigram"| DB
    Agent -->|"Persist Chat, Nippou, Tickets"| DB
    Ingest -->|"embed_texts(dim=768)"| LLM["OpenAI-Compatible Provider\n(OpenAI / Gemini / MOCK_LLM)"]
    Agent -->|"chat_completion_stream + tools"| LLM
```

---

## 2. RBAC-Scoped Hybrid RAG Pipeline / ハイブリッドRAG検索フロー

```mermaid
flowchart LR
    Q["User Query + JWT User"] --> Scope["SQL RBAC Filter\nstatus='INDEXED' AND\n(ADMIN OR scope IN ('ALL', user.dept))"]
    Q --> Embed["LLMClient.embed_texts\n(768-dim Vector)"]

    Scope --> Vec["Vector Top-20\npgvector cosine (<=>)"]
    Embed --> Vec

    Scope --> Kw["Keyword Top-20\npg_trgm similarity +\nILIKE exact boost"]
    Q --> Kw

    Vec --> RRF["Reciprocal Rank Fusion\nscore = 1/(60+r_vec) + 1/(60+r_kw)"]
    Kw --> RRF

    RRF --> TopK["Top-5 RetrievedChunks\n(doc_title, page_number, snippet, score)"]
```

---

## 3. AI Agent Tool-Calling & SSE Sequence / エージェント実行シーケンス

```mermaid
sequenceDiagram
    actor User
    participant FE as Next.js (/chat)
    participant API as POST /api/v1/chat/stream
    participant Agent as Agent Loop (max 3 rounds)
    participant DB as PostgreSQL 16
    participant LLM as OpenAI-Compatible LLM

    User->>FE: Send message (e.g. policy Q or 日報作成)
    FE->>API: POST + Bearer JWT
    API->>DB: Save user message to chat_messages
    API->>LLM: Stream completion with 4 tool schemas
    LLM-->>Agent: Tool call delta (search_internal_docs / create_nippou / create_ticket)
    Agent-->>FE: event: status ("Searching internal docs...")
    Agent->>DB: Execute RBAC-scoped query / insert record
    Agent-->>FE: event: tool_action (JSON + record_id)
    opt search_internal_docs
        Agent-->>FE: event: citation (JSON array)
    end
    Agent->>LLM: Send tool result -> stream grounded response
    loop Streaming tokens
        LLM-->>Agent: delta.content
        Agent-->>FE: event: token
    end
    Agent->>DB: Persist assistant message + citations + tool_actions
    Agent-->>FE: event: done (session_id, message_id)
```
