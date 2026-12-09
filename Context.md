Tên dự án đề xuất: KensakuAgent (社内ナレッジ検索・業務AIエージェント) — Hệ thống Trợ lý Tra cứu Tài liệu Nội bộ \& Tự động hóa Báo cáo ngày (日報) tích hợp RAG và AI Agent.Tài liệu dưới đây được thiết kế theo chuẩn Upstream của công ty Nhật để bạn vừa đưa vào repo làm portfolio, vừa copy trực tiếp cho agent thực thi theo từng pha.Phần 1: Đặc tả Yêu cầu (SRS)1.1. Phạm vi \& Phân quyền người dùng (RBAC + Department Scoping)Hệ thống mô phỏng môi trường làm việc nội bộ tại doanh nghiệp Nhật với 3 vai trò và phân tách dữ liệu chặt chẽ theo phòng ban (IT, HR, SALES, ALL):Vai tròQuyền tài liệu (RAG)Quyền AI Agent \& Nghiệp vụADMINUpload, xóa, gắn phạm vi phòng ban cho mọi tài liệu; chạy RAG Evaluation.Toàn quyền xem/sửa mọi Ticket và Nippou.MANAGERTra cứu tài liệu ALL + phòng ban của mình; upload tài liệu phòng ban mình.Xem Nippou của thành viên cùng phòng ban; cập nhật trạng thái Ticket.STAFFChỉ tra cứu tài liệu ALL + phòng ban của mình (cách ly hoàn toàn phòng ban khác).Chat RAG, nhờ Agent tạo Nippou, tạo Ticket, xem lịch sử bản thân.1.2. Yêu cầu chức năng (Functional Requirements)FR-01 | Xác thực \& Phân quyền: Đăng nhập bằng email/mật khẩu, cấp JWT (HS256, secret key trên server), bảo vệ toàn bộ API theo vai trò (role) và phòng ban (department).FR-02 | Quản lý \& Nạp tài liệu (Ingestion Pipeline):Hỗ trợ upload file .pdf, .md, .txt (tối đa 10MB/file), gán thuộc tính department\_scope (ALL, IT, HR, SALES).Tách văn bản giữ nguyên số trang (với PDF), chia đoạn (chunking) theo cấu trúc tiếng Nhật/Anh có phần gối đầu (overlap), sinh vector embedding và lưu vào PostgreSQL.Theo dõi trạng thái xử lý (PENDING → INDEXED / FAILED), hỗ trợ xóa tài liệu đồng thời xóa sạch toàn bộ chunk liên quan.FR-03 | Hỏi đáp RAG có Hybrid Search \& Trích dẫn nguồn:Kết hợp tìm kiếm ngữ nghĩa (Vector Cosine Similarity bằng pgvector) và tìm kiếm từ khóa (Trigram bằng pg\_trgm — xử lý tốt chuỗi Kanji/Katakana và mã quy định mà full-text search mặc định không tách từ tiếng Nhật được), trộn điểm bằng Reciprocal Rank Fusion (RRF).Lọc quyền phòng ban bắt buộc ngay tại câu lệnh SQL trước khi đưa ngữ cảnh vào LLM.Trả lời dạng SSE Streaming, đính kèm danh sách trích dẫn (document\_title, page\_number, snippet). Nếu không tìm thấy thông tin trong tài liệu được phép xem, bắt buộc từ chối trả lời thay vì tự bịa (chống hallucination).FR-04 | AI Agent thực thi tác vụ nghiệp vụ (Function Calling):search\_internal\_docs: Tra cứu quy định, tài liệu đặc tả nội bộ.create\_nippou: Trích xuất nội dung trao đổi để tự động tạo Báo cáo ngày (日報 gồm: việc đã làm, khó khăn/vấn đề, kế hoạch ngày mai) và lưu DB.create\_ticket: Tạo phiếu yêu cầu nội bộ (ví dụ: xin cấp quyền VPN, báo lỗi laptop, hỏi thủ tục HR) với mức độ ưu tiên (LOW, MEDIUM, HIGH).get\_my\_records: Tra cứu lại danh sách Nippou hoặc Ticket đã tạo của người dùng hiện tại.FR-05 | Bảng điều khiển Nghiệp vụ (Dashboard): Xem, tìm kiếm, lọc danh sách Nippou theo ngày và cập nhật trạng thái Ticket (OPEN → IN\_PROGRESS → RESOLVED).FR-06 | Thử nghiệm \& Đánh giá RAG (Evaluation Suite): Script độc lập chạy bộ 20 câu hỏi kiểm thử (tiếng Nhật + tiếng Anh, bao gồm câu hỏi kiểm tra chặn rò rỉ phòng ban và câu hỏi ngoài phạm vi), tự động đo Hit Rate@5, MRR, Latency, so sánh 3 cấu hình (Vector-only vs Hybrid chunk=300 vs Hybrid chunk=500) và xuất bảng Markdown.1.3. Yêu cầu phi chức năng (Non-Functional Requirements)Bảo mật dữ liệu: Nhân viên phòng IT tuyệt đối không thể trích xuất nội dung từ tài liệu gán nhãn HR qua bất kỳ prompt nào (kiểm soát ở tầng DB query, không chỉ dựa vào system prompt).Hiệu năng: Thời gian nhận token đầu tiên (TTFT) dưới 2 giây với SSE streaming; quá trình tách file và sinh embedding chạy bất đồng bộ (FastAPI BackgroundTasks).Vận hành \& Triển khai: Chạy toàn bộ hệ thống bằng 1 lệnh docker compose up --build; tích hợp GitHub Actions (chạy pytest, ruff, tsc --noEmit, next build, kiểm tra build Docker).Dữ liệu mẫu (Seed Data): Khởi tạo sẵn 3 tài khoản demo (admin, it\_staff, hr\_staff) và 4 tài liệu quy định công ty giả lập bằng tiếng Nhật (Quy định chấm công ALL, Hướng dẫn bảo mật IT, Quy định quyết toán chi phí ALL, Chính sách lương thưởng HR) để nhà tuyển dụng bấm thử được ngay.Phần 2: Thiết kế Hệ thống (System Design)2.1. Kiến trúc tổng thểPlaintext+-------------------------------------------------------------------+

|                     Frontend (Next.js 15 / TS)                    |

|  \[Chat \& Citation Drawer] \[Document Admin] \[Nippou / Ticket UI]   |

+-------------------------------+-----------------------------------+

&#x20;                               | REST API \& SSE Streaming (JWT)

&#x20;                               v

+-------------------------------------------------------------------+

|                    Backend (FastAPI / Python 3.12)                |

|  +------------------+  +-------------------+  +----------------+  |

|  | Auth \& RBAC      |  | Ingestion Worker  |  | Agent \& RAG    |  |

|  | (JWT HS256)      |  | (PyMuPDF + Chunk) |  | (Hybrid + RRF) |  |

|  +------------------+  +-------------------+  +----------------+  |

+-------------------+---------------------------+-------------------+

&#x20;                   | SQLAlchemy Async          | OpenAI-Compatible SDK

&#x20;                   v                           v

+-----------------------------------+   +---------------------------+

| PostgreSQL 16 (pgvector + pg\_trgm)|   | LLM \& Embedding Provider  |

| - Relational: users, nippou, ...  |   | (Gemini / OpenAI via env) |

| - Vector: embedding vector(768)   |   +---------------------------+

| - Trigram Index: Japanese search  |

+-----------------------------------+

Lựa chọn kỹ thuật then chốt:Chuẩn hóa 768 chiều (vector(768)) cho cột embedding để tương thích cả Gemini Embedding lẫn OpenAI text-embedding-3-small (dimensions=768), chuyển đổi nhà cung cấp LLM chỉ qua biến môi trường .env mà không cần migrate lại database.Viết trực tiếp vòng lặp Agent Tool-Calling bằng Python thuần (không bọc qua framework nặng như LangChain) giúp kiểm soát chặt luồng streaming, dễ viết unit test và dễ giải thích từng dòng code khi phỏng vấn.2.2. Thiết kế Cơ sở dữ liệu (PostgreSQL 16)SQLCREATE EXTENSION IF NOT EXISTS vector;

CREATE EXTENSION IF NOT EXISTS pg\_trgm;



\-- 1. Người dùng

CREATE TABLE users (

&#x20;   id UUID PRIMARY KEY DEFAULT gen\_random\_uuid(),

&#x20;   email VARCHAR(255) UNIQUE NOT NULL,

&#x20;   password\_hash VARCHAR(255) NOT NULL,

&#x20;   full\_name VARCHAR(120) NOT NULL,

&#x20;   role VARCHAR(20) NOT NULL CHECK (role IN ('ADMIN', 'MANAGER', 'STAFF')),

&#x20;   department VARCHAR(30) NOT NULL CHECK (department IN ('IT', 'HR', 'SALES', 'GENERAL')),

&#x20;   created\_at TIMESTAMPTZ DEFAULT NOW()

);



\-- 2. Tài liệu nội bộ

CREATE TABLE documents (

&#x20;   id UUID PRIMARY KEY DEFAULT gen\_random\_uuid(),

&#x20;   title VARCHAR(255) NOT NULL,

&#x20;   filename VARCHAR(255) NOT NULL,

&#x20;   file\_type VARCHAR(10) NOT NULL,

&#x20;   department\_scope VARCHAR(30) NOT NULL CHECK (department\_scope IN ('ALL', 'IT', 'HR', 'SALES')),

&#x20;   status VARCHAR(20) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'INDEXED', 'FAILED')),

&#x20;   chunk\_count INT DEFAULT 0,

&#x20;   error\_message TEXT,

&#x20;   uploaded\_by UUID REFERENCES users(id),

&#x20;   created\_at TIMESTAMPTZ DEFAULT NOW()

);



\-- 3. Các đoạn văn bản + Vector Embedding

CREATE TABLE document\_chunks (

&#x20;   id UUID PRIMARY KEY DEFAULT gen\_random\_uuid(),

&#x20;   document\_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,

&#x20;   chunk\_index INT NOT NULL,

&#x20;   page\_number INT DEFAULT 1,

&#x20;   content TEXT NOT NULL,

&#x20;   embedding VECTOR(768) NOT NULL,

&#x20;   created\_at TIMESTAMPTZ DEFAULT NOW()

);

CREATE INDEX idx\_chunks\_embedding ON document\_chunks USING hnsw (embedding vector\_cosine\_ops);

CREATE INDEX idx\_chunks\_trgm ON document\_chunks USING gin (content gin\_trgm\_ops);



\-- 4. Lịch sử hội thoại

CREATE TABLE chat\_sessions (

&#x20;   id UUID PRIMARY KEY DEFAULT gen\_random\_uuid(),

&#x20;   user\_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

&#x20;   title VARCHAR(255) NOT NULL DEFAULT 'New Chat',

&#x20;   created\_at TIMESTAMPTZ DEFAULT NOW()

);



CREATE TABLE chat\_messages (

&#x20;   id UUID PRIMARY KEY DEFAULT gen\_random\_uuid(),

&#x20;   session\_id UUID NOT NULL REFERENCES chat\_sessions(id) ON DELETE CASCADE,

&#x20;   role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant')),

&#x20;   content TEXT NOT NULL,

&#x20;   citations JSONB DEFAULT '\[]'::jsonb,

&#x20;   tool\_actions JSONB DEFAULT '\[]'::jsonb,

&#x20;   created\_at TIMESTAMPTZ DEFAULT NOW()

);



\-- 5. Báo cáo ngày (日報 - Nippou)

CREATE TABLE nippou\_reports (

&#x20;   id UUID PRIMARY KEY DEFAULT gen\_random\_uuid(),

&#x20;   user\_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

&#x20;   report\_date DATE NOT NULL DEFAULT CURRENT\_DATE,

&#x20;   done\_tasks TEXT NOT NULL,

&#x20;   issues TEXT DEFAULT '',

&#x20;   next\_plan TEXT NOT NULL,

&#x20;   created\_at TIMESTAMPTZ DEFAULT NOW()

);



\-- 6. Phiếu yêu cầu nội bộ (Ticket)

CREATE TABLE tickets (

&#x20;   id UUID PRIMARY KEY DEFAULT gen\_random\_uuid(),

&#x20;   created\_by UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

&#x20;   title VARCHAR(255) NOT NULL,

&#x20;   description TEXT NOT NULL,

&#x20;   priority VARCHAR(20) NOT NULL DEFAULT 'MEDIUM' CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH')),

&#x20;   target\_department VARCHAR(30) NOT NULL CHECK (target\_department IN ('IT', 'HR', 'SALES', 'GENERAL')),

&#x20;   status VARCHAR(20) NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'IN\_PROGRESS', 'RESOLVED')),

&#x20;   created\_at TIMESTAMPTZ DEFAULT NOW()

);

2.3. Thiết kế API chínhNhómMethod \& EndpointChức năngAuthPOST /api/v1/auth/loginĐăng nhập, trả JWT + thông tin role, department.AuthGET /api/v1/auth/meLấy thông tin người dùng hiện tại.DocsPOST /api/v1/documents/uploadUpload PDF/MD/TXT + department\_scope, kích hoạt background indexing.DocsGET /api/v1/documentsLiệt kê tài liệu trong phạm vi quyền được xem.DocsDELETE /api/v1/documents/{id}Xóa tài liệu và toàn bộ vector chunks (ADMIN / chủ sở hữu).ChatGET /api/v1/chat/sessionsLấy danh sách phiên chat của user.ChatPOST /api/v1/chat/streamGửi tin nhắn, chạy Agent + Hybrid RAG, trả về luồng SSE (token, citation, tool\_action, done).NippouGET /api/v1/nippou / POST /api/v1/nippouXem hoặc tạo thủ công báo cáo ngày.TicketGET /api/v1/tickets / PATCH /api/v1/tickets/{id}Xem danh sách ticket và cập nhật trạng thái xử lý.2.4. Cấu trúc thư mục MonorepoPlaintextkensaku-agent/

├── CLAUDE.md                     # Ngữ cảnh chuẩn để agent đọc xuyên suốt

├── docker-compose.yml            # PostgreSQL (pgvector) + Backend + Frontend

├── .env.example                  # Mẫu cấu hình biến môi trường

├── .github/workflows/ci.yml      # Lint + Pytest + TypeCheck + Docker Build

├── docs/

│   ├── architecture.md           # Sơ đồ kiến trúc, luồng RAG \& Agent (JP/EN)

│   └── eval\_report.md            # Kết quả so sánh thử nghiệm RAG

├── backend/

│   ├── Dockerfile

│   ├── pyproject.toml

│   ├── alembic/                  # Database migrations

│   ├── app/

│   │   ├── main.py               # FastAPI app + CORS + OpenAPI metadata

│   │   ├── core/                 # config.py, security.py (JWT), database.py

│   │   ├── models/               # SQLAlchemy models

│   │   ├── schemas/              # Pydantic v2 request/response schemas

│   │   ├── api/v1/               # auth, documents, chat, nippou, tickets

│   │   ├── services/

│   │   │   ├── ingestion.py      # PDF/MD parser + chunker + embedder

│   │   │   ├── retrieval.py      # RBAC-scoped Hybrid Search (pgvector + pg\_trgm + RRF)

│   │   │   ├── llm\_client.py     # Unified LLM \& Embedding client (OpenAI-compatible)

│   │   │   └── agent.py          # Tool-calling loop + SSE generator

│   │   └── seed.py               # Tạo demo users + 4 tài liệu mẫu tiếng Nhật

│   ├── eval/

│   │   ├── dataset.json          # 20 câu hỏi test (JP/EN + RBAC leakage + OOS)

│   │   └── run\_eval.py           # Script đo Hit@5, MRR, Latency -> Markdown

│   └── tests/                    # Pytest unit \& integration tests (mock LLM)

└── frontend/

&#x20;   ├── Dockerfile

&#x20;   ├── package.json

&#x20;   └── src/

&#x20;       ├── app/                  # login, chat, documents, nippou, tickets

&#x20;       ├── components/           # ChatWindow, CitationPanel, ToolBadge, Sidebar

&#x20;       └── lib/                  # api.ts, sse.ts, auth.ts

