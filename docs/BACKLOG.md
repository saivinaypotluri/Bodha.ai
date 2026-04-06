# Bodha LMS — implementation backlog

**Rules:** Implement **one module at a time**, in **M# order**, unless a dependency forces a pause. Do not expand scope into the next module. Each module has **acceptance criteria** and **definition of done (DoD)**.

**Status legend:** `Not started` | `In progress` | `Blocked` | `Done`

---

## Global definition of done (every module)

- [ ] Changes comply with the relevant [`.cursor/*_RULES.md`](../.cursor/) files.
- [ ] No secrets committed; `.env.example` updated if new env vars appear.
- [ ] Linter/typecheck pass for touched packages (backend Ruff/mypy or frontend ESLint/tsc as applicable once tooling exists).
- [ ] Tests added or updated per [TESTING_RULES.md](../.cursor/TESTING_RULES.md) when the module introduces behavior (minimal bar: critical paths for backend services/routers).
- [ ] `README.md` updated if setup/run steps change.

---

## M0 — Planning artifacts

**Goal:** Stable planning docs for module-by-module execution.

**Dependencies:** None.

**Deliverables**

- [x] [PLAN.md](./PLAN.md) (this repo)
- [x] [BACKLOG.md](./BACKLOG.md) (this file)

**Acceptance criteria**

- [x] Backlog lists modules in dependency order with AC and DoD.
- [x] Plan references all `.cursor` rule files and schema decision.

**Status:** Done

---

## M1 — Monorepo scaffold & local infra

**Goal:** Runnable empty shell: Docker Compose (Postgres + pgvector + Redis), backend and frontend package skeletons, README.

**Dependencies:** M0

**Deliverables**

- `docker-compose.yml` (Postgres 16 + pgvector image, Redis)
- `backend/` — `pyproject.toml`, `app/main.py` stub, `Dockerfile` optional
- `frontend/` — Vite React TS `strict`, Tailwind installed, empty `App`
- Root `README.md` (how to start DB/Redis, run API, run UI)
- `.gitignore`, `.env.example` (placeholders only)

**Acceptance criteria**

- [ ] `docker compose up -d` starts Postgres and Redis; health reachable.
- [ ] Backend installs and runs `uvicorn` (or equivalent) with a root `/health` returning JSON (DB/Redis checks may stub until M2).
- [ ] Frontend `npm run dev` serves a page.

**Status:** Not started

---

## M2 — Database schema & Alembic

**Goal:** Full relational model + pgvector + migrations; seed `system_config` defaults.

**Dependencies:** M1

**Deliverables**

- Alembic configured for **async** SQLAlchemy
- Initial migration: tables per [DATABASE_RULES.md](../.cursor/DATABASE_RULES.md) (`users`, `topics`, `topic_user_access`, `resources`, `resource_chunks`, `embedding_cache`, quiz tables, awards, pomodoro_logs, leaderboard_events, `system_config`, `audit_logs`, `refresh_tokens`)
- `CREATE EXTENSION vector`
- IVFFlat / GIN indexes as per rules (where autogenerate misses, hand-edit migration)
- Documented **chunk delete strategy** (soft `deleted_at` on chunks vs hard delete on resource soft-delete) in a short `docs/adr-chunk-delete.md` or README section

**Acceptance criteria**

- [ ] `alembic upgrade head` applies cleanly on empty DB.
- [ ] `resource_chunks.embedding` is `vector(3072)` (or documented reduced dim, never mixed).
- [ ] `system_config` contains default keys from BACKEND_RULES (quiz min/max, top_k, model, etc.).

**Status:** Not started

---

## M3 — Core API platform & authentication

**Goal:** FastAPI app with middleware, envelopes, exceptions; Google OAuth + RS256 JWT + refresh cookie + rotation/reuse detection.

**Dependencies:** M2

**Deliverables**

- `core/config`, `security`, `dependencies`, `exceptions`, `logging`, request_id middleware
- Security headers + CORS allowlist from env ([SECURITY_RULES.md](../.cursor/SECURITY_RULES.md))
- Routers: `auth` (login callback, refresh, logout)
- `refresh_tokens` persistence (hashed, family_id, reuse invalidates family)
- Frontend: login page, axios instance, in-memory access token, **silent refresh** on 401

**Acceptance criteria**

- [ ] Valid Google flow creates/updates `users` and returns access JWT.
- [ ] Refresh cookie path works; reuse of old refresh after rotation fails and kills family.
- [ ] Access token never stored in `localStorage`.
- [ ] Integration tests cover 401/refresh and reuse attack per TESTING_RULES.

**Status:** Not started

---

## M4 — Topics, RBAC, admin & topic access

**Goal:** Topic CRUD (admin), `topic_user_access` grant/revoke, user listing/role change endpoints; user sees only allowed topics.

**Dependencies:** M3

**Deliverables**

- Repositories + services + routers: `topics`, `admin` (subset: users, assignments)
- Dependencies: `require_admin`, `verify_topic_access` (admin bypass)
- Frontend: topic list (sidebar), admin screens for topic create, assign users to topic

**Acceptance criteria**

- [ ] Non-admin cannot create/delete topics or change `system_config`.
- [ ] User without access gets 403 on topic-scoped routes (API + UI forbidden).
- [ ] Audit log entries for grant/revoke and topic mutations (if audit table wired in this module or M13—must be complete before M18).

**Status:** Not started

---

## M5 — Resources: upload, storage, Celery ingestion

**Goal:** Upload to local disk, magic-byte validation, async ingestion, resource status polling.

**Dependencies:** M4

**Deliverables**

- `resources` router: upload, list, delete (soft), download/signed access per rules
- Celery app + `ingest_resource` task: parse, chunk (text path), embed (stub acceptable behind interface until M6), write chunks, set status
- Frontend: dropzone, progress, status polling until terminal state
- Banner: disable Ask/Learn/Quiz while any resource in topic is `processing`

**Acceptance criteria**

- [ ] Upload returns immediately with resource id; ingestion completes in worker.
- [ ] Max size and MIME validation enforced server-side.
- [ ] Filenames on disk are UUID-based; original name only in DB.

**Status:** Not started

---

## M6 — Embedding & retrieval services

**Goal:** Gemini Embedding 2 wrapper with cache, hybrid retrieval + RRF, strict topic filter.

**Dependencies:** M5

**Deliverables**

- `services/embedding.py` — task-prefixed strings, `embedding_cache`, batching where used
- `services/retrieval.py` — pgvector + FTS + RRF, `top_k` from `system_config`
- Repository methods for vector queries **always** including `topic_id` (+ soft-delete predicates)
- Unit tests: retrieval never returns chunks from another topic

**Acceptance criteria**

- [ ] Cache hit skips Gemini call for identical content hash.
- [ ] Query embedding uses `task:retrieval query\n\n{q}` prefix.
- [ ] `EXPLAIN` or logged plan shows topic prefilter strategy (document in PR/commit message).

**Status:** Not started

---

## M7 — LLM service & Ask mode

**Goal:** Hugging Face inference wrapper + RAG orchestration + Ask API + UI.

**Dependencies:** M6

**Deliverables**

- `services/llm.py`, `services/rag.py` — sanitization, citations, context trimming, Redis LLM cache + invalidation on ingest
- Router `ask` — conversation history, out-of-scope behavior
- Frontend Ask mode: typing state, citation badges, out-of-scope callout

**Acceptance criteria**

- [ ] Ask answers only from retrieved context; explicit message when context insufficient.
- [ ] Redis cache key includes topic id; invalidation on new resource for topic.
- [ ] Rate limit applied (Redis sliding window) — may share M13 if centralized middleware lands there; **must be done before calling Ask “done”**.

**Status:** Not started

---

## M8 — Learn mode

**Goal:** Module list + module content + per-module 3-question mini-quiz; progress persistence.

**Dependencies:** M7

**Deliverables**

- Router `learn` — modules outline, module content, mini-quiz generate/grade (JSON contracts)
- Frontend: module navigator, quiz gate, `localStorage` progress key `{userId}:{topicId}:modules`

**Acceptance criteria**

- [ ] Cannot open module N+1 until module N mini-quiz passed (per client + server validation).
- [ ] Content and quizzes grounded in retrieved chunks for the topic.

**Status:** Not started

---

## M9 — Quiz mode

**Goal:** Full quiz generation (single LLM call), one-at-a-time UI, scoring, session persistence.

**Dependencies:** M7 (can parallelize with M8 after M7, but sequence M8→M9 is acceptable)

**Deliverables**

- Router `quiz` — generate, submit answer or batch scoring per API design, store `quiz_sessions` / `quiz_answers`
- Frontend: difficulty + count, progress bar, reveal correct + citation, results summary

**Acceptance criteria**

- [ ] Questions generated only from topic KB; citations stored or reconstructable.
- [ ] Server validates question count within admin min/max from `system_config`.

**Status:** Not started

---

## M10 — Search

**Goal:** Topic-scoped search across resource metadata + semantic/hybrid content as per rules.

**Dependencies:** M6

**Deliverables**

- Router `search` with pagination (cursor-based for large sets)
- Frontend: debounced search UI

**Acceptance criteria**

- [ ] Results never include other topics’ content.
- [ ] API envelope and errors consistent with global pattern.

**Status:** Not started

---

## M11 — Topic leaderboard

**Goal:** Redis sorted sets per topic; scoring from quiz outcomes; weekly/all-time views; daily cap.

**Dependencies:** M9

**Deliverables**

- `services/leaderboard.py`, router `leaderboard`
- Persist `leaderboard_events` as source of truth; Redis derived
- Frontend: tabs weekly/all-time, show user rank even if not top 10

**Acceptance criteria**

- [ ] Difficulty weights read from `system_config`.
- [ ] Daily session cap enforced per TESTING_RULES scenarios.

**Status:** Not started

---

## M12 — Awards

**Goal:** Server-evaluated badges; API read; UI gallery + toast on new award.

**Dependencies:** M9 (quiz triggers), M7 (ask trigger), Pomodoro log (M13) for timer awards—or defer those awards until M13

**Deliverables**

- `services/awards.py`, router `awards`
- Frontend awards modal/page

**Acceptance criteria**

- [ ] Awards granted only server-side; client cannot self-assign.
- [ ] Trigger matrix documented in code comments or README.

**Status:** Not started

---

## M13 — Pomodoro log, rate limits, audit hardening

**Goal:** `POST /pomodoro/log`; Redis rate limiting tiers; audit logging completeness.

**Dependencies:** M3 (audit partial), any routers that should log

**Deliverables**

- Rate limit middleware (per IP/user/role) + `Retry-After`
- Audit logs for SECURITY_RULES event list (where not already done)
- Pomodoro API + wire frontend widget completion to API

**Acceptance criteria**

- [ ] 429 responses include `Retry-After`.
- [ ] Rate limit failure mode for Redis: fail closed for abuse-prone endpoints per DATABASE_RULES.

**Status:** Not started

---

## M14 — Frontend shell & design system

**Goal:** Sketch UI tokens, fonts, layout shell, routing, guards.

**Dependencies:** M3

**Deliverables**

- Tailwind sketch theme, `components/ui/*` primitives
- `router.tsx`, `ProtectedRoute`, `RequireAdmin`, lazy routes
- Providers: QueryClient, auth

**Acceptance criteria**

- [ ] WCAG AA contrast for text; focus visible; `aria` on icon buttons and live regions per FRONTEND_RULES.

**Status:** Not started

---

## M15 — Frontend topics, resources, admin

**Goal:** Full UI for M4–M5 flows.

**Dependencies:** M14, M4, M5

**Deliverables**

- Feature folders: `topics`, `resources`, `admin` per FRONTEND_RULES
- React Query keys in `constants/queryKeys.ts`

**Acceptance criteria**

- [ ] Forms use RHF + Zod; mutations invalidate correct queries.

**Status:** Not started

---

## M16 — Frontend Ask, Learn, Quiz

**Goal:** Complete mode experiences.

**Dependencies:** M15, M7–M9

**Deliverables**

- `features/ask`, `learn`, `quiz` complete per FRONTEND_RULES mode sections

**Acceptance criteria**

- [ ] Learn progress survives refresh; quiz cannot navigate back to prior questions.

**Status:** Not started

---

## M17 — Frontend leaderboard, awards, Pomodoro widget

**Goal:** Engagement UI.

**Dependencies:** M16, M11, M12, M13

**Deliverables**

- `features/leaderboard`, `awards`, `pomodoro` — Web Audio only, no external audio CDN

**Acceptance criteria**

- [ ] Pomodoro logs to backend on completed focus/break as specified.

**Status:** Not started

---

## M18 — Test suite & CI

**Goal:** Automated quality gate.

**Dependencies:** All prior modules (iterate until green)

**Deliverables**

- Backend: pytest coverage focus on services + critical router matrix
- Frontend: Vitest + MSW; primitive snapshots only
- GitHub Actions: lint, typecheck, test, build

**Acceptance criteria**

- [ ] CI passes on clean checkout following README.
- [ ] Coverage policy: meet or document gap list if below 80% with rationale and follow-up tasks.

**Status:** Not started

---

## Backlog maintenance

When scope changes:

1. Add a new **Mx** module **in order** with dependencies adjusted—avoid renumbering completed modules; use `M17a` style only if unavoidable.
2. Record the change and date at the bottom of this file.

_Change log_

- _2026-04-05 — Initial backlog created._
