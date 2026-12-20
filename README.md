# Bodha.ai (Bodha LMS)

**Topic-isolated, permission-aware RAG learning platform** with **Ask**, **Learn**, and **Quiz** modes—engineered with hybrid retrieval (`pgvector` + Reciprocal Rank Fusion), RS256 asymmetric JWT authentication, per-topic RBAC, prompt-injection sanitization, async Celery ingestion, and offline-safe embedding/LLM fallbacks.

> **Why this isn't just another RAG chatbot:** Most LLM demos call an API from a single script with zero tenant isolation, auth, or failure paths. Bodha.ai is built like a deployable multi-user platform: strict per-topic access control, security headers (`HSTS`, `CSP`, `X-Frame-Options: DENY`), async document ingestion, graceful degraded-mode fallbacks when external API keys are absent, and a reproducible evaluation suite in [`evals/`](evals/).

---

## Architecture

```mermaid
flowchart LR
  User["User / Admin Browser"] --> FE["Frontend\nReact 18 · TypeScript · Vite\nTailwind · TanStack Query · Zustand"]
  FE -->|"REST /api/v1 (RS256 JWT)"| API["Backend API (FastAPI)\n11 Routers · Security Headers\nX-Request-Id · RBAC Guard"]

  API --> Auth["Google OAuth 2.0\nRS256 JWT + Refresh Cookie"]
  API --> PG[("PostgreSQL 16 + pgvector\n3072-dim ResourceChunk\nTopics · Users · Quiz · Audit")]
  API --> Redis[("Redis 7\nCache · Celery Broker")]
  API -->|"Enqueue ingestion"| Celery["Celery Worker\ningest_resource task\nPyMuPDF · 400-tok chunks (50 overlap)"]
  Celery --> PG
  Celery --> Emb["Embedding Service\nGemini (3072-dim) +\nDeterministic Fallback"]

  API --> Ret["Retrieval & RAG Service\nhybrid_retrieve + RRF\n(topic_id scoped)"]
  Ret --> PG
  Ret --> LLM["LLM Service\nsanitize_user_text +\nHugging Face / Offline Fallback"]
```

---

## Key Engineering Decisions & Trade-offs

| Area | Design Choice | Why / Trade-off |
|---|---|---|
| **Multi-tenant RAG isolation** | `require_topic_access` dependency + mandatory `topic_id` scoping in `hybrid_retrieve` | Admins bypass; standard users only query granted `TopicUserAccess` topics—eliminates cross-topic data leakage. |
| **Hybrid retrieval quality** | `hybrid_retrieve` + **Reciprocal Rank Fusion (RRF)** on `pgvector/pgvector:pg16` (3072-dim) | Combines semantic similarity with lexical matching without needing a separate managed vector database. |
| **Degraded-mode reliability** | Deterministic 3072-dim embedding fallback + offline LLM fallback when API keys are blank | Enables deterministic local dev, CI tests, and offline demos with zero external API spend. |
| **Async document ingestion** | Celery (`ingest_resource`) + Redis broker + PyMuPDF chunking (400 tokens, 50 overlap) | Keeps HTTP upload endpoints responsive and exposes polling status via `/resources/{id}/status`. |
| **Auth & HTTP hardening** | Google OAuth 2.0, **RS256** JWT access tokens, HTTP-only refresh cookie, `HSTS`/`CSP`/`X-Frame-Options: DENY` | Asymmetric signing decouples verification from issuing; strict headers reduce XSS/clickjacking surface. |
| **AI-assisted repo discipline** | `.cursor/BACKEND_RULES.md`, `FRONTEND_RULES.md`, `SECURITY_RULES.md`, `DATABASE_RULES.md` | Enforces consistent architectural, security, and schema standards across human and AI-assisted edits. |

---

## Evaluation Suite (`evals/`)

Verify core retrieval, safety, chunking, and fallback invariants offline—no external API keys required:

```bash
cd backend
python ../evals/run_evals.py
```

Checks included in [`evals/run_evals.py`](evals/run_evals.py) and [`evals/test_cases.json`](evals/test_cases.json):
- **Reciprocal Rank Fusion (RRF):** Verifies rank ordering, duplicate merging across semantic/lexical lists, and empty-list handling.
- **Chunking (`chunk_text`):** Verifies 400-token chunking, 50-token overlap continuity, and short/empty document edge cases.
- **Deterministic Embedding Fallback:** Verifies exact `3072`-dim output, determinism for identical inputs, and distinction across different texts.
- **Prompt Sanitization (`sanitize_user_text`):** Verifies control-character/prompt-boundary sanitization against adversarial inputs.
- **Static Isolation Audit:** Verifies `require_topic_access` and `topic_id` scoping are present in retrieval/ask paths.

```text
Bodha.ai Offline Evaluation Summary
========================================================================
[PASS] rrf::overlap_promoted_to_top               top='doc-b', expected='doc-b'
[PASS] rrf::single_list_preserves_order           top='doc-1', expected='doc-1'
[PASS] rrf::empty_inputs                          got len=0
[PASS] sanitize::normal_question                  len=52, contains_expected=True
[PASS] sanitize::prompt_injection_stripped        len=32, contains_expected=True, stripped(ignore previous instructions)=True, stripped(System:)=True
[PASS] sanitize::special_tokens_stripped          len=30, contains_expected=True, stripped(<|im_start|>)=True, stripped(<|endoftext|>)=True, stripped(Assistant:)=True
[PASS] embedding::determinism_dimension_and_unit_norm dim=3072, norm=1.000000, deterministic=True, distinct=True
[PASS] chunking::long_text_splits_with_overlap    chunks=5 (expected >=2)
[PASS] chunking::short_text_single_chunk          chunks=1 (expected 1)
[PASS] chunking::empty_text_no_crash              chunks=1
[PASS] isolation::ask_router_rbac                 require_topic_access enforced in ask router
[PASS] isolation::retrieval_topic_scope           topic_id scoped in hybrid_retrieve
[PASS] isolation::deps_topic_access               TopicUserAccess & require_admin defined
[PASS] observability::langfuse_fail_open          graceful no-op when Langfuse keys are unset
========================================================================
Total: 14/14 passed
```

---

## Demo Walkthrough

> *Optional high-impact upgrade:* Record a 60–90 second Loom/GIF showing: Google Sign-In → Create Topic & Upload PDF → Celery Ingestion (`ready`) → Ask Mode (grounded answer) → Learn/Quiz Mode → Admin access-control toggle. Replace this line with `![Bodha Demo](docs/demo.gif)`.

---

## API Surface (`/api/v1`)

| Router | Key Endpoints |
|---|---|
| `auth` | `GET /google/login`, `GET /google/callback`, `POST /refresh`, `POST /logout` |
| `topics` | `GET /`, `GET /{topic_id}` |
| `resources` | `GET /topics/{topic_id}/resources`, `POST /topics/{topic_id}/resources`, `DELETE .../resources/{resource_id}`, `GET .../status` |
| `ask` | `POST /topics/{topic_id}/ask` |
| `learn` | `GET /topics/{topic_id}/learn/modules`, `GET .../modules/{module_id}`, `POST .../modules/{module_id}/quiz` |
| `quiz` | `POST /topics/{topic_id}/quiz/generate`, `POST .../sessions/{session_id}/answer`, `POST .../complete` |
| `search` | `GET /` |
| `admin` | `GET /users`, `POST /topics`, `POST /topics/{topic_id}/users`, `GET /config`, `PATCH /config` |
| `leaderboard` | `GET /topics/{topic_id}/leaderboard`, `GET /topics/{topic_id}/leaderboard/db` |
| `awards` | `GET /` |
| `pomodoro` | `POST /log` |
| `health` | `GET /health` (Postgres + Redis readiness check) |

---

## Tech Stack

- **Backend:** Python 3.10+ (3.12+ recommended), FastAPI, async SQLAlchemy, Alembic, Celery, PyMuPDF, `google-generativeai`, `httpx`, Pytest
- **Data & Infra:** PostgreSQL 16 + `pgvector` (3072-dim), Redis 7, Docker Compose
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router v7, TanStack React Query, Zustand, React Hook Form + Zod, Axios, `react-dropzone`, Vitest + MSW + Testing Library

---

## Local Setup

### Prerequisites
- Docker & Docker Compose
- Python **3.10+** (3.12+ recommended)
- Node.js **20+**
- OpenSSL (for RS256 JWT key pair)

### 1. Start Postgres (`pgvector`) & Redis
```bash
docker compose up -d
docker compose ps   # wait until postgres & redis report healthy
```

### 2. Configure Environment
Copy [`.env.example`](.env.example) → `.env` (optional root) and [`backend/.env.example`](backend/.env.example) → `backend/.env`:

| Variable | Notes |
|---|---|
| `DATABASE_URL` | e.g. `postgresql+asyncpg://bodha:bodha@localhost:5432/bodha` |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Match Docker defaults in `.env.example` |
| `JWT_PRIVATE_KEY_PATH`, `JWT_PUBLIC_KEY_PATH` | Relative to `backend/` when running `uvicorn` from `backend/` (e.g. `../keys/...`) |
| `CORS_ORIGINS`, `FRONTEND_URL`, `API_PUBLIC_URL` | Local dev: `http://localhost:5173`, `http://localhost:8000` |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Required for Google OAuth sign-in |
| `GEMINI_API_KEY`, `HUGGINGFACE_API_TOKEN` | Optional — empty triggers deterministic embeddings / offline LLM fallback |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | Optional — enables **Langfuse** tracing (`bodha-rag-ask` retrieval & generation spans) |

### 3. Generate RS256 JWT Keys (repo root)
```bash
mkdir -p keys uploads
openssl genrsa -out keys/jwt_private.pem 2048
openssl rsa -in keys/jwt_private.pem -pubout -out keys/jwt_public.pem
```

### 4. Install Backend & Run Migrations
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
alembic upgrade head
```

### 5. Run Services (3 terminals)
```bash
# Terminal 1 — FastAPI (from backend/, venv active)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2 — Celery ingestion worker (from backend/, venv active)
celery -A app.workers.celery_app worker -l info

# Terminal 3 — Vite frontend (from frontend/)
npm install && npm run dev
```
- **UI:** `http://localhost:5173`
- **Swagger / OpenAPI Docs:** `http://localhost:8000/docs`
- **Health:** `http://localhost:8000/health`

### Google OAuth Setup
In [Google Cloud Console](https://console.cloud.google.com/), create an OAuth **Web application** client with authorized redirect URI:
```text
http://localhost:8000/api/v1/auth/google/callback
```
*(First signed-in user is bootstrapped as **Admin**.)*

### Verify, Evaluate & Observe
```bash
cd backend && pytest
python ../evals/run_evals.py          # offline invariant checks (14/14, no keys needed)
python ../evals/deepeval_rag.py       # optional DeepEval Faithfulness/Relevancy/Precision (needs OPENAI_API_KEY)
cd ../frontend && npm run test && npm run build
```

---

## Project Engineering Rules
See `.cursor/BACKEND_RULES.md`, `.cursor/FRONTEND_RULES.md`, `.cursor/SECURITY_RULES.md`, `.cursor/DATABASE_RULES.md`, `docs/PLAN.md`, and `docs/BACKLOG.md`.
