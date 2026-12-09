# KensakuAgent (社内ナレッジ検索・業務AIエージェント)

Enterprise Hybrid RAG & Business AI Agent built with **FastAPI**, **PostgreSQL 16 (`pgvector` + `pg_trgm`)**, **OpenAI-Compatible SDK**, and **Next.js 15 (TypeScript)**.

> 🇯🇵 **日本語 / Japanese Summary**
> **KensakuAgent** は、部署別アクセス制御（RBAC）を備えた**ハイブリッドRAG（ベクトル検索 × 日本語トライグラム検索 + RRF）**と、会話から自動で**日報（日報作成）**や**社内チケット（起票）**を登録する **AI Agent（Tool Calling + SSE Streaming）** を統合した業務支援システムです。

---

## Key Features / 主な機能

1. **RBAC + Department-Level Data Isolation (部署別アクセス制御)**
   - Enforced at the **PostgreSQL SQL query layer** (`documents.department_scope IN ('ALL', user.department)` for `STAFF`/`MANAGER`; unrestricted for `ADMIN`), never relying solely on LLM prompts.
   - Prevents cross-department leakage (e.g., IT staff `tanaka@demo.jp` cannot retrieve HR salary policies in `hr_salary_grade.md`).
2. **Japanese/English Hybrid RAG with Reciprocal Rank Fusion (RRF)**
   - Combines `pgvector` HNSW cosine distance (`embedding <=> query_vec`, `VECTOR(768)`) and `pg_trgm` trigram similarity (`similarity` / `word_similarity` + `ILIKE` boost) using RRF (`k=60`).
   - Preserves PDF page numbers via PyMuPDF and splits Japanese/English text recursively (`chunk_size=500`, `chunk_overlap=80`, respecting `。`, `\n\n`, `\n`).
3. **Tool-Calling AI Agent with SSE Streaming**
   - Native Python tool loop (up to 3 rounds) supporting `search_internal_docs`, `create_nippou`, `create_ticket`, and `get_my_records`.
   - Streams `status`, `tool_action`, `citation`, `token`, and `done` Server-Sent Events in real time.
4. **Business Dashboards & Evaluation Suite**
   - Next.js 15 UI for AI Chat + Citation Drawer, Document Ingestion, Nippou Daily Reports, and Support Tickets.
   - Automated 20-query RAG evaluation benchmark (`backend/eval/run_eval.py`) comparing Vector-only vs Hybrid RRF configurations.

---

## Quick Start / クイックスタート (1-Command Startup)

### 1. Configure Environment Variables
```bash
cp .env.example .env
# Set LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, EMBEDDING_MODEL
# Or set MOCK_LLM=true to run completely offline without an API key
```

### 2. Start All Services (`db`, `backend`, `frontend`)
```bash
docker compose up --build
```
- **Frontend UI**: http://localhost:3000
- **Backend Swagger / OpenAPI**: http://localhost:8000/docs

### 3. Seed Demo Users & Index 4 Japanese Sample Documents
In a second terminal:
```bash
docker compose exec backend python -m app.seed --ingest
```

---

## Demo Accounts & RBAC Verification / デモアカウント・権限分離テスト

All demo accounts use password: `Password123!`

| Account | Email | Role | Department | Accessible Document Scope |
| :--- | :--- | :--- | :--- | :--- |
| **Admin** | `admin@demo.jp` | `ADMIN` | `GENERAL` | `ALL`, `IT`, `HR`, `SALES` |
| **IT Staff (Tanaka)** | `tanaka@demo.jp` | `STAFF` | `IT` | `ALL`, `IT` |
| **HR Staff (Sato)** | `sato@demo.jp` | `STAFF` | `HR` | `ALL`, `HR` |

### RBAC Isolation Test Scenario
1. Sign in as **IT Staff (`tanaka@demo.jp`)** on `/login` (one-click Demo Fill supported).
2. Ask: `G3グレードの理論年収レンジと賞与評価係数を教えてください。`
   - Result: SQL filtering excludes `hr_salary_grade.md` (`HR`), so the agent reports no accessible matching information.
3. Sign in as **HR Staff (`sato@demo.jp`)** and ask the exact same question.
   - Result: Retrieves `hr_salary_grade.md` and returns grounded salary bands (`680万円 〜 880万円`) with `[人事給与グレード・賞与評価基準 - p.1]` citation.

---

## RAG Evaluation Methodology / RAG精度評価

Run the 20-query benchmark (`backend/eval/dataset.json`: 12 JA factual, 4 EN cross-lingual, 2 RBAC isolation, 2 out-of-scope):

```bash
# Offline / CI deterministic check
python backend/eval/run_eval.py --mock

# Live LLM provider evaluation (requires .env with LLM_API_KEY)
python backend/eval/run_eval.py
```

Outputs a Markdown comparison table across 3 configurations (`Vector-only 500/80`, `Hybrid RRF 300/50`, `Hybrid RRF 500/80`) to [docs/eval_report.md](docs/eval_report.md), tracking **Hit Rate@5**, **MRR@5**, **RBAC Leakage (0%)**, and **Avg Latency (ms)**.

---

## Local Development & Verification / ローカル検証

```bash
# Backend lint & tests
cd backend
ruff check .
pytest -v

# Frontend lint, typecheck & build
cd ../frontend
npm run lint
npx tsc --noEmit
npm run build
```

See [docs/architecture.md](docs/architecture.md) for system, Hybrid RAG, and Agent sequence diagrams.
