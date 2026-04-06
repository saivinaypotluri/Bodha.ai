# Bodha LMS — master plan

This file is the **canonical high-level plan** for the repository. Work is executed **one backlog module at a time**; see [BACKLOG.md](./BACKLOG.md) for ordered tasks, acceptance criteria, and definition of done.

## How to use this document

1. Pick the **next** module in [BACKLOG.md](./BACKLOG.md) (lowest `M#` not marked Done).
2. Implement only that module’s scope; avoid drive-by changes in unrelated areas.
3. When the module meets **all** acceptance criteria, mark it Done in the backlog and open the next module.

## Product summary

- **Topic-isolated knowledge**: Each topic has its own resources and embeddings. Retrieval and LLM calls are **always** scoped by `topic_id`. Cross-topic questions get an explicit out-of-scope response, not answers from another topic.
- **Modes**: **Ask** (Q&A + citations), **Learn** (generated modules + **3-question mini-quiz gate** per module), **Quiz** (difficulty + count, one question at a time, citations after submit).
- **Roles**: **Admin** (topics, resources, user/topic access, `system_config`) and **User** (only assigned topics).
- **Auth**: Google OAuth only; JWT access (short-lived) + refresh (httpOnly cookie, hashed in DB, family rotation / reuse detection).
- **Tech**: FastAPI, PostgreSQL + **pgvector** `vector(3072)`, Redis, Celery, Gemini Embedding 2, Hugging Face Inference LLM, React + Vite + TypeScript + Tailwind (sketch UI), local file storage under `uploads/{topic_id}/{resource_id}/`.

## Sources of truth (non-negotiable)

All implementation must comply with:

| Area | File |
|------|------|
| Backend layering, RAG, Celery | [`.cursor/BACKEND_RULES.md`](../.cursor/BACKEND_RULES.md) |
| Frontend structure, modes, Pomodoro | [`.cursor/FRONTEND_RULES.md`](../.cursor/FRONTEND_RULES.md) |
| Auth, headers, rate limits, audit | [`.cursor/SECURITY_RULES.md`](../.cursor/SECURITY_RULES.md) |
| Schema, pgvector, Redis keys | [`.cursor/DATABASE_RULES.md`](../.cursor/DATABASE_RULES.md) |
| Latency targets, caching | [`.cursor/PERFORMANCE_RULES.md`](../.cursor/PERFORMANCE_RULES.md) |
| pytest / Vitest / CI | [`.cursor/TESTING_RULES.md`](../.cursor/TESTING_RULES.md) |

## Repository layout (target)

```
Bodha/
├── backend/                 # FastAPI: routers → services → repositories
├── frontend/                # Vite React app per FRONTEND_RULES
├── docs/
│   ├── PLAN.md              # this file
│   └── BACKLOG.md           # module backlog
├── docker-compose.yml       # Postgres (pgvector), Redis
├── .env.example
└── README.md
```

## Architecture (concise)

```mermaid
flowchart LR
  subgraph client [Frontend]
    UI[React_Vite]
  end
  subgraph api [FastAPI]
    R[Routers]
    S[Services]
    RE[Repositories]
  end
  subgraph data [Data]
    PG[(Postgres_pgvector)]
    RD[(Redis)]
    FS[Local_uploads]
  end
  subgraph workers [Celery]
    W[Ingest_embed_tasks]
  end
  UI --> R
  R --> S
  S --> RE
  RE --> PG
  S --> RD
  S --> FS
  R --> W
  W --> PG
  W --> RD
```

- **Ingestion**: upload → validate → queue Celery → parse/chunk/embed → `resource_chunks` + `embedding_cache` → resource `ready` / `failed`.
- **RAG**: embed query with `task:retrieval query` prefix → hybrid vector + FTS + RRF → top-K (from `system_config`) → LLM with strict topic context and citation instructions → optional Redis LLM cache (invalidate on new resource for topic).

## Schema decision (explicit)

`DATABASE_RULES.md` examples reference `deleted_at` on `resource_chunks` while the table sketch omits it. **Choose one strategy before M2 is marked Done** and document it in `BACKLOG.md` module M2 notes:

- **Option A**: Add `deleted_at` to `resource_chunks` and soft-delete chunks with the resource.
- **Option B**: On resource soft-delete, **hard-delete** chunk rows (and embeddings) while keeping the resource row soft-deleted for audit.

Retrieval must exclude deleted resources’ chunks in either case.

## Phases (maps to backlog modules)

| Phase | Backlog modules |
|-------|-----------------|
| Foundation | M1–M2 |
| Security & identity | M3 |
| Domain & admin | M4 |
| Knowledge base ingest | M5 |
| Intelligence layer | M6–M10 |
| Engagement & ops | M11–M13 |
| Client application | M14–M17 |
| Quality gate | M18 |

## Environment variables (inventory)

Document full list in root `.env.example` as modules land. Minimum set:

- `DATABASE_URL`, `REDIS_URL`
- RSA key pair paths or PEM content for JWT (RS256)
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, OAuth redirect URLs
- `GEMINI_API_KEY` (or Vertex config if used)
- `HUGGINGFACE_API_TOKEN`
- `CORS_ORIGINS` (explicit list; never `*`)
- `UPLOAD_BASE_DIR`, public `FRONTEND_URL` for OAuth

## Cursor plan file

The Cursor-generated plan (same content, different packaging) lives outside this repo under the editor’s plans path; **this `docs/PLAN.md` is the repo-local source** for humans and CI/docs links.
