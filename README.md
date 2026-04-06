# Bodha LMS

Topic-isolated learning system: Ask, Learn, and Quiz modes with RAG (Gemini / deterministic embeddings fallback + Hugging Face LLM), Google OAuth, Admin/User roles, and per-topic access control.

## Prerequisites

- Docker & Docker Compose
- Python **3.10+** (3.12+ recommended)
- Node.js 20+
- OpenSSL (JWT key generation)

## One-time local setup

### 1. Data services

From the **repo root**:

```bash
docker compose up -d
```

Wait until Postgres and Redis are healthy (`docker compose ps`).

### 2. Environment

- Copy [`.env.example`](.env.example) → `.env` (optional root file).
- Copy [`backend/.env.example`](backend/.env.example) → `backend/.env`.

Fill in at least:

| Variable | Notes |
|----------|--------|
| `DATABASE_URL` | e.g. `postgresql+asyncpg://bodha:bodha@localhost:5432/bodha` |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Match Docker defaults in `.env.example` |
| `JWT_PRIVATE_KEY_PATH`, `JWT_PUBLIC_KEY_PATH` | Paths relative to **`backend/`** when you run `uvicorn` from `backend/` (see example: `../keys/...`) |
| `CORS_ORIGINS`, `FRONTEND_URL`, `API_PUBLIC_URL` | Local dev: `http://localhost:5173`, `http://localhost:8000` |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Required for sign-in |
| `GEMINI_API_KEY`, `HUGGINGFACE_API_TOKEN` | Optional; empty → deterministic embeddings / offline LLM fallback |

### 3. JWT keys (repo root)

```bash
mkdir -p keys
openssl genrsa -out keys/jwt_private.pem 2048
openssl rsa -in keys/jwt_private.pem -pubout -out keys/jwt_public.pem
```

### 4. Backend venv, install, migrations

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -U pip
pip install -e ".[dev]"
alembic upgrade head
```

Alembic loads **`backend/.env`** automatically (see `alembic/env.py`). You can still `set DATABASE_URL=...` in the shell if needed.

### 5. Uploads directory

Ensure `UPLOAD_BASE_DIR` exists (e.g. `../uploads` from `backend/` per `.env.example`):

```bash
mkdir -p uploads
```

## Run the app (each time)

**API** (from `backend/`, venv active):

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Celery** (ingestion; separate terminal, same venv):

```bash
celery -A app.workers.celery_app worker -l info
```

**Frontend**:

```bash
cd frontend
npm install
npm run dev
```

- UI: http://localhost:5173  
- API docs: http://localhost:8000/docs  
- Vite proxies `/api` to the backend in dev.

## Google OAuth

In [Google Cloud Console](https://console.cloud.google.com/), OAuth client type **Web application**, **Authorized redirect URI**:

`http://localhost:8000/api/v1/auth/google/callback`

Match `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `API_PUBLIC_URL` in `backend/.env`.

## First-time product flow

1. Sign in with Google — **first user** becomes **admin** (bootstrap).
2. **Admin**: create a topic; **grant topic access** to other users if they are not admins (admins see all topics).
3. **Upload** a resource; wait until status is **ready** (Celery must be running).
4. Open the topic → **Ask / Learn / Quiz**.

## Verify

```bash
cd backend && pytest
cd frontend && npm run test && npm run build
```

## Project rules

See `.cursor/BACKEND_RULES.md`, `FRONTEND_RULES.md`, `SECURITY_RULES.md`, `DATABASE_RULES.md`, and `docs/PLAN.md` / `docs/BACKLOG.md`.
