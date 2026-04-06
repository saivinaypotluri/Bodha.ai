# Backend Rules — FastAPI
# Stack: FastAPI · Python · Celery · Redis · Local File Storage · Gemini Embedding 2 · HuggingFace LLM

---

## 1. Project Structure

- **ALWAYS** follow strict router → service → repository layering. Routers handle HTTP only. Services handle business logic only. Repositories handle DB queries only. Never mix layers.
- **NEVER** write raw SQL or call the DB directly from a router. Always route through a service which calls a repository.
- **ALWAYS** place background tasks (embedding generation, file ingestion) in `app/workers/tasks.py` as Celery tasks. Never run them inline in a request cycle.
- **ALWAYS** group routers in `app/routers/`. One file per domain: `auth.py`, `topics.py`, `resources.py`, `ask.py`, `learn.py`, `quiz.py`, `leaderboard.py`, `admin.py`, `search.py`, `awards.py`.
- **NEVER** import from one router into another router. Shared logic belongs in services.

```
backend/
├── app/
│   ├── main.py
│   ├── core/
│   │   ├── config.py          # Pydantic Settings
│   │   ├── security.py        # JWT, token helpers
│   │   ├── dependencies.py    # get_db, get_current_user, require_admin
│   │   ├── exceptions.py      # Custom exception classes
│   │   └── logging.py         # Structured log setup
│   ├── routers/
│   ├── models/
│   │   ├── db/                # SQLAlchemy ORM models
│   │   └── schemas/           # Pydantic request/response schemas
│   ├── services/
│   │   ├── embedding.py       # Gemini Embedding 2 wrapper
│   │   ├── retrieval.py       # Hybrid search + re-ranking
│   │   ├── llm.py             # HuggingFace Inference wrapper
│   │   ├── ingestion.py       # Parse → chunk → embed pipeline
│   │   ├── rag.py             # Full RAG orchestration
│   │   ├── leaderboard.py     # Redis sorted set ops
│   │   └── awards.py          # Award evaluation logic
│   ├── repositories/
│   ├── workers/
│   │   ├── celery_app.py
│   │   └── tasks.py
│   └── db/
│       ├── session.py
│       └── migrations/        # Alembic files
├── tests/
├── pyproject.toml
├── Dockerfile
└── docker-compose.yml
```

---

## 2. FastAPI App Conventions

- **ALWAYS** use `APIRouter` with a `prefix` and `tags` on every router module.
- **ALWAYS** define a `lifespan` context manager in `main.py` for startup/shutdown (DB pool init, Redis connect, Celery health check).
- **ALWAYS** add CORS middleware with an explicit `allow_origins` list from environment config. Never use `allow_origins=["*"]` in any environment.
- **ALWAYS** add a `/health` endpoint that checks DB connectivity and Redis connectivity and returns their status separately.
- **NEVER** use synchronous blocking calls (`requests.get`, `time.sleep`) inside async route handlers. Use `httpx.AsyncClient` or `asyncio`.
- **ALWAYS** use `Depends()` for all injectable dependencies: `get_db`, `get_current_user`, `require_admin`, `get_redis`, `get_config`, `verify_topic_access`.
- **ALWAYS** return consistent response envelopes on every endpoint:
  ```python
  # Success
  {"success": True, "data": ..., "meta": {"page": 1, "total": 42}}

  # Error
  {"success": False, "error": {"code": "TOPIC_NOT_FOUND", "message": "Topic does not exist"}}
  ```
- **NEVER** expose raw exception messages or stack traces to the client. Map all exceptions in a centralized handler registered in `main.py`.

---

## 3. Pydantic Schemas

- **ALWAYS** use separate Pydantic models for request bodies, response bodies, and DB ORM models. Never reuse the same schema across all three.
- **ALWAYS** name schemas descriptively: `TopicCreateRequest`, `TopicResponse`, `TopicDB`.
- **ALWAYS** set `model_config = ConfigDict(from_attributes=True)` on response schemas built from ORM objects.
- **ALWAYS** use `Field(...)` with `min_length`, `max_length`, `gt`, `ge` constraints on all user-supplied fields.
- **NEVER** expose internal fields (`embedding`, `deleted_at`, `hashed_token`, `file_path`) in response schemas.
- **ALWAYS** use `Annotated` types for reusable field validators:
  ```python
  TopicName = Annotated[str, Field(min_length=1, max_length=100, strip_whitespace=True)]
  ```

---

## 4. Configuration Management

- **ALWAYS** use `pydantic_settings.BaseSettings` in `app/core/config.py` for all environment variables. Never use `os.environ.get()` in business logic.
- **ALWAYS** define required secrets (API keys, DB URL, JWT private key) without defaults so the app fails fast on misconfiguration at startup.
- **ALWAYS** load config as a singleton via `lru_cache`:
  ```python
  @lru_cache
  def get_settings() -> Settings:
      return Settings()
  ```
- **NEVER** hardcode any URL, port, timeout, model name, chunk size, or limit. All tunable parameters belong in config or the `system_config` DB table.
- **ALWAYS** maintain a `.env.example` file listing every required variable with a placeholder value. Never commit `.env`.

---

## 5. Authentication & Authorization Dependencies

- **ALWAYS** validate JWT in a `get_current_user` dependency applied at the router level, not per-route.
- **ALWAYS** create a `require_admin` dependency that calls `get_current_user` then asserts `user.role == "admin"`. Apply it to every admin-only router prefix.
- **ALWAYS** create a `verify_topic_access` dependency that confirms the user has a row in `topic_user_access` OR is an admin before any topic-scoped operation.
- **NEVER** trust any role or ID claim from the request body. Derive user identity from the validated JWT only.
- **ALWAYS** implement refresh token rotation: on each refresh, invalidate the old token family entry and issue a new pair.
- **ALWAYS** store refresh tokens hashed (bcrypt) in the DB. A token stolen from the DB is useless without the raw value.

---

## 6. File Handling (Local Storage)

- **ALWAYS** store uploaded files under a structured local path:
  `uploads/{topic_id}/{resource_id}/{uuid_filename}`.
- **ALWAYS** sanitize filenames with `pathlib.Path(filename).name` and strip all path separators before constructing any OS path.
- **ALWAYS** validate file type by reading magic bytes (first 512 bytes) using `python-magic`. Never trust the file extension or the `Content-Type` header alone.
- **ALWAYS** enforce the admin-configured max file size by reading the upload stream in chunks and rejecting before writing to disk if the limit is exceeded.
- **NEVER** serve files via a public URL or raw `FileResponse` without verifying the requesting user has topic access first.
- **ALWAYS** return a `job_id` immediately after upload. Ingestion (parse → chunk → embed) runs as a Celery task. The client polls `/resources/{id}/status`.
- **ALWAYS** clean up the local file if the Celery ingestion task fails permanently after all retries. Never leave orphaned files on disk.
- **NEVER** use the original user-supplied filename as the OS-level filename. Generate a UUID-based name. Store the original display name in the DB only.
- **ALWAYS** store file paths as relative paths in the DB. Construct the full absolute path at serve time using `settings.UPLOAD_BASE_DIR + relative_path`.

---

## 7. RAG Pipeline — Ingestion

- **ALWAYS** run ingestion as a Celery task. Mark resource status as `processing` on upload, `ready` on success, `failed` on permanent failure.
- **ALWAYS** follow this ingestion sequence: receive file → validate → parse to content → clean → chunk (text) or prepare (native modality) → embed → store chunks + vectors.
- **ALWAYS** prefix chunk text with task instruction before embedding:
  `"task:retrieval document\n\n{chunk_text}"`
- **NEVER** call the Gemini Embedding API without first checking the SHA-256 hash of the content against the `embedding_cache` table. On cache hit, reuse the stored vector.
- **ALWAYS** use a sentence-aware text splitter with 512-token windows and 50-token overlap. Never cut mid-sentence. Prepend resource name and section heading to each chunk.
- **ALWAYS** store per chunk: `chunk_index`, `resource_id`, `topic_id`, `chunk_text` (raw, for citation), `embedding vector(3072)`.
- **ALWAYS** handle each modality correctly:

| Modality | Within Limits | Exceeds Limits |
|---|---|---|
| PDF | Send raw to Gemini Embedding 2 | Extract text → chunk → embed |
| Image (PNG/JPEG) | Send raw (max 6 per request) | Reject with error |
| Audio (MP3/WAV) | Send raw (max 80 seconds) | Extract transcript → embed |
| Video (MP4/MOV) | Send raw (max 2 minutes) | Extract transcript → embed |
| DOCX/PPTX/HTML/CSV/TXT/MD | Extract text → chunk → embed | Split into parts |

---

## 8. RAG Pipeline — Retrieval & Generation

- **ALWAYS** scope every vector retrieval query with `WHERE topic_id = :topic_id AND deleted_at IS NULL`. Topic isolation is non-negotiable. Never retrieve across topic boundaries.
- **ALWAYS** use hybrid retrieval: cosine similarity (pgvector) + Postgres full-text search fused via Reciprocal Rank Fusion.
- **ALWAYS** retrieve top-K chunks where K is admin-configurable (default 5). Never hardcode K.
- **ALWAYS** prefix the user query with task instruction before embedding it:
  `"task:retrieval query\n\n{user_query}"`
- **ALWAYS** pass retrieved chunk source names into the LLM prompt so citations can be returned to the user.
- **ALWAYS** include this instruction in every LLM system prompt:
  > *"You are a tutor for the topic '{topic_name}'. Answer only using the provided context. If the question cannot be answered from the context, say so explicitly. Do not use any external knowledge."*
- **NEVER** pass raw user input directly into the LLM prompt without sanitization. Strip prompt injection patterns and excessive whitespace first.
- **ALWAYS** count tokens before sending to the LLM. If the combined payload exceeds the model's context window, remove full chunks from the bottom up. Never truncate mid-chunk.
- **ALWAYS** cache LLM responses in Redis: key is `sha256(topic_id + normalized_query)`, TTL 1 hour. Invalidate when a new resource is added to the topic.

---

## 9. Error Handling

- **ALWAYS** define custom exception classes in `app/core/exceptions.py`:
  `AuthError`, `ForbiddenError`, `NotFoundError`, `ValidationError`, `RateLimitError`, `IngestionError`, `TopicAccessError`.
- **ALWAYS** register exception handlers for all custom classes in `main.py`, mapped to correct HTTP status codes.
- **ALWAYS** log the full stack trace server-side. Return only a safe, generic message with an error code to the client.
- **NEVER** catch bare `Exception` and swallow it silently. Log it and re-raise as a typed custom exception.
- **ALWAYS** use `try/finally` in file upload handlers to guarantee temp files are cleaned up even on failure.
- **ALWAYS** set a hard 30-second timeout on HuggingFace Inference API calls. Return `503` with `Retry-After: 30` on timeout rather than hanging.
- **ALWAYS** implement exponential backoff with jitter for HuggingFace API retries: base 1s, cap 16s, max 3 attempts.

---

## 10. Logging

- **ALWAYS** use structured JSON logging via `structlog` or `python-json-logger`. Never use `print()` in production code.
- **ALWAYS** include in every log entry: `timestamp`, `level`, `request_id`, `user_id` (if authenticated), `endpoint`, `duration_ms`.
- **ALWAYS** generate a UUID `request_id` per request in middleware and attach it to request state and all logs within that request lifecycle.
- **NEVER** log PII (email, full name, file contents, raw tokens, API keys). Log IDs and metadata only.
- **ALWAYS** log every admin action to the `audit_logs` DB table: actor ID, action type, entity type, entity ID, timestamp, and a JSONB metadata field.

---

## 11. Rate Limiting

- **ALWAYS** apply Redis sliding-window rate limiting on all endpoints.
- **ALWAYS** apply stricter limits on auth endpoints: max 10 requests/min per IP.
- **ALWAYS** apply strictest limits on LLM-backed endpoints (`/ask`, `/learn`, `/quiz/generate`): max 20 requests/min per user.
- **ALWAYS** return a `Retry-After` header in seconds on every `429` response.
- **ALWAYS** use different rate limit tiers per role: Admin gets higher limits than User.

---

## 12. Admin Configurable Parameters

All tunable values live in the `system_config` table. Loaded into Redis cache (TTL 5 min) on first access. No restart required for changes. Admin-configurable params include:

- `max_file_size_mb` — per resource upload limit
- `accepted_file_types` — list of allowed MIME types
- `quiz_min_questions` / `quiz_max_questions` — range for quiz generation
- `retrieval_top_k` — chunks returned per RAG query
- `default_llm_model` — HuggingFace model ID
- `llm_temperature` — generation temperature
- `max_resources_per_topic` — hard cap per topic
- `pomodoro_focus_minutes` / `pomodoro_break_minutes` — default durations
- `leaderboard_daily_session_cap` — max sessions counted per day per user
- `enable_reranking` — toggle cross-encoder re-ranking on/off
- `difficulty_score_weights` — Beginner/Intermediate/Advanced multipliers for leaderboard
