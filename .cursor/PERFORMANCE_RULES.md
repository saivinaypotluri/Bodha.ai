# Performance Rules
# Stack: FastAPI · React · PostgreSQL + pgvector · Redis · Celery · Gemini Embedding 2 · HuggingFace LLM

---

## 1. Response Time Targets

These are the P95 targets every endpoint must meet. Instrument every endpoint and alert when P95 exceeds 2x the target.

| Endpoint | P95 Target | Bottleneck |
|---|---|---|
| `GET /topics` | < 100ms | DB query |
| `GET /topics/{id}/resources` | < 150ms | DB query |
| `POST /ask` | < 8s | LLM generation |
| `POST /learn/modules` | < 3s | LLM generation (module list) |
| `POST /learn/modules/{id}/content` | < 10s | LLM generation |
| `POST /quiz/generate` | < 12s | LLM generation |
| `GET /leaderboard/{topic_id}` | < 50ms | Redis sorted set |
| `POST /resources/upload` (acceptance) | < 200ms | File write + job queue |
| `GET /resources/{id}/status` | < 80ms | DB query |
| `GET /search` | < 500ms | Hybrid retrieval |

---

## 2. Embedding Performance

- **ALWAYS** batch embedding requests during ingestion. The Gemini Embedding API supports batching. Group up to 100 text chunks per API call rather than one call per chunk.
- **ALWAYS** check the SHA-256 hash cache (`embedding_cache` table) before every embedding API call. Cache hit = zero API latency, zero cost:
  ```python
  content_hash = hashlib.sha256(content.encode()).hexdigest()
  cached = await embedding_cache_repo.get(content_hash)
  if cached:
      return cached.embedding  # Skip API call entirely
  ```
- **ALWAYS** run embedding generation in Celery workers, never in the FastAPI request thread. Workers scale independently and do not block API responses.
- **NEVER** embed the same content twice. If a user uploads a duplicate resource (same content, different filename), detect by hash and reuse existing embeddings.
- **ALWAYS** set a per-request timeout on Gemini Embedding API calls (10 seconds). Retry with exponential backoff on transient failures: 1s → 2s → 4s (max 3 attempts).

---

## 3. LLM Performance

- **ALWAYS** cache LLM responses in Redis for identical queries within the same topic:
  ```python
  cache_key = f"lms:prod:llm_cache:{sha256(f'{topic_id}:{normalized_query}')}"
  cached = await redis.get(cache_key)
  if cached:
      return json.loads(cached)
  # ... call LLM, then:
  await redis.setex(cache_key, 3600, json.dumps(response))  # TTL: 1 hour
  ```
- **ALWAYS** invalidate the LLM response cache for a topic when any new resource is successfully ingested into that topic.
- **ALWAYS** set a hard 30-second timeout on HuggingFace Inference API calls. Return `503 Service Unavailable` with `Retry-After: 30` on timeout rather than letting the request hang.
- **ALWAYS** implement exponential backoff with jitter for HuggingFace API retries:
  ```python
  base = 1.0
  for attempt in range(3):
      try:
          return await call_llm(prompt)
      except TimeoutError:
          wait = base * (2 ** attempt) + random.uniform(0, 0.5)
          await asyncio.sleep(wait)
  raise LLMUnavailableError()
  ```
- **ALWAYS** count tokens before sending to the LLM. If the payload exceeds the model's context window, remove full chunks from the bottom up — never truncate mid-chunk.
- **NEVER** generate quiz questions one at a time. Always generate the full set in a single LLM call as a structured JSON response, then parse and store them. This minimizes LLM API calls per quiz session.

---

## 4. Database Performance

- **ALWAYS** run `EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)` on every new query before shipping it. No query reaches production without a verified query plan.
- **ALWAYS** apply `LIMIT` on every query that could return unbounded rows — including admin queries and internal analytics.
- **NEVER** use `OFFSET`-based pagination for large datasets. Use cursor-based pagination keyed on `(created_at, id)`. OFFSET degrades linearly as page depth increases.
- **NEVER** perform N+1 queries. Use SQLAlchemy's `selectinload` or `joinedload` for related data. Verify with SQLAlchemy's echo logging in development.
- **ALWAYS** pre-filter by `topic_id` before pgvector similarity search. Never run a similarity search across the entire `resource_chunks` table:
  ```sql
  -- CORRECT: pre-filter reduces search space
  WITH scoped AS (
    SELECT id, embedding FROM resource_chunks
    WHERE topic_id = :topic_id AND deleted_at IS NULL
  )
  SELECT id, 1 - (embedding <=> :query_vec) AS score FROM scoped
  ORDER BY embedding <=> :query_vec LIMIT 5;
  ```
- **ALWAYS** configure the SQLAlchemy connection pool with `pool_pre_ping=True` to avoid connection errors on stale connections.
- **ALWAYS** use `RETURNING` on `INSERT` and `UPDATE` statements to avoid a follow-up `SELECT`.
- **ALWAYS** run `ANALYZE` after bulk inserts. The query planner needs up-to-date statistics after large data changes.
- **ALWAYS** monitor `pg_stat_statements` for queries exceeding 500ms. Alert and optimize before they cause user-facing latency.

---

## 5. Redis Performance

- **ALWAYS** use Redis pipelining for multiple related commands to reduce round-trips:
  ```python
  async with redis.pipeline(transaction=True) as pipe:
      pipe.zadd(leaderboard_key, {user_id: new_score})
      pipe.expire(leaderboard_key, 30 * 86400)
      await pipe.execute()
  ```
- **ALWAYS** use `ZADD` with the `NX` or `XX` flag intentionally. `NX` adds only if member doesn't exist; `XX` updates only if it does. Using the wrong flag corrupts leaderboard scores.
- **ALWAYS** use `ZREVRANGE` with `WITHSCORES` for leaderboard retrieval. Scores come with the data in a single command — no second round-trip.
- **NEVER** use `KEYS *` in production Redis. Use `SCAN` with a cursor for key iteration if needed.
- **ALWAYS** use `GETDEL` (Redis 6.2+) for single-use tokens (signed file download tokens) to read and delete atomically.

---

## 6. File Ingestion Performance

- **ALWAYS** stream file uploads to disk using chunked reading. Never buffer an entire large file in memory:
  ```python
  async with aiofiles.open(dest_path, 'wb') as f:
      while chunk := await file.read(1024 * 1024):  # 1MB chunks
          await f.write(chunk)
          total_size += len(chunk)
          if total_size > max_size:
              await f.close()
              os.remove(dest_path)
              raise FileTooLargeError()
  ```
- **ALWAYS** process multiple resources in a topic concurrently using Celery's parallel task execution. Do not queue them serially.
- **ALWAYS** use Celery's `chord` or `group` primitives when a set of parallel ingestion tasks must all complete before marking a batch as ready.
- **ALWAYS** store ingestion job progress in Redis (percentage complete) so the frontend status poller gets meaningful progress, not just pending/done.

---

## 7. Frontend Performance

- **ALWAYS** lazy-load every route with `React.lazy`. The initial JS bundle must be under 200KB gzipped.
- **ALWAYS** preload the next likely route on hover using React Router's `loader` or a custom prefetch hook. A user hovering over "Quiz Mode" means the Quiz bundle should start loading.
- **ALWAYS** use `Suspense` with content-shaped skeleton screens — not spinners — for lazy-loaded routes and async data. Skeletons prevent layout shift.
- **ALWAYS** virtualize lists longer than 50 items using `@tanstack/react-virtual`. The leaderboard, resource list, and quiz history all qualify.
- **ALWAYS** debounce search input at 300ms before firing the query. Throttle Pomodoro timer state updates to 1-second intervals via `setInterval`.
- **ALWAYS** set explicit `width` and `height` on all images (resource thumbnails, award icons, avatars) to prevent Cumulative Layout Shift (CLS).
- **NEVER** import an entire library for one function. Use named imports. Incorrect: `import _ from 'lodash'`. Correct: `import debounce from 'lodash/debounce'`.
- **ALWAYS** add `rel="preconnect"` for Google Fonts in `index.html`:
  ```html
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  ```
- **ALWAYS** set appropriate `Cache-Control` headers on static assets served by the dev/prod server. Fingerprinted assets (Vite output): `max-age=31536000, immutable`. `index.html`: `no-cache`.

---

## 8. React Query Caching

- **ALWAYS** set `staleTime` per query. Data that changes rarely should not refetch on every window focus:
  ```ts
  useQuery({ queryKey: topicKeys.all, staleTime: 5 * 60 * 1000 })         // Topics: 5 min
  useQuery({ queryKey: leaderboardKeys.topic(id), staleTime: 30 * 1000 }) // Leaderboard: 30 sec
  useQuery({ queryKey: configKeys.system, staleTime: 10 * 60 * 1000 })    // Config: 10 min
  ```
- **ALWAYS** use `refetchInterval` only during active polling (resource ingestion status). Stop polling immediately when status is terminal (`ready` or `failed`):
  ```ts
  useQuery({
    queryKey: resourceKeys.status(id),
    refetchInterval: (data) => data?.status === 'processing' ? 3000 : false,
  })
  ```
- **ALWAYS** use `placeholderData: keepPreviousData` on paginated and filtered queries to prevent content flash during navigation.

---

## 9. Background Job Performance (Celery)

- **ALWAYS** configure Celery with Redis as both broker and result backend.
- **ALWAYS** set task time limits:
  ```python
  @app.task(soft_time_limit=120, time_limit=180)  # Soft: raises exception. Hard: kills worker.
  def ingest_resource(resource_id: str): ...
  ```
- **ALWAYS** use separate Celery queues for different priority levels:
  - `high` — ingestion status updates, award evaluation
  - `default` — file ingestion, embedding generation
  - `low` — leaderboard recalculation, pomodoro logging, analytics
- **ALWAYS** set `task_acks_late=True` so tasks are only acknowledged after successful completion. Prevents task loss on worker crash.
- **ALWAYS** configure `task_max_retries=3` with exponential backoff for transient failures (API timeouts, DB connection issues).
- **NEVER** run CPU-intensive tasks (text extraction, chunking) and I/O-intensive tasks (embedding API calls) in the same Celery worker pool. Use `prefork` concurrency for CPU tasks and `gevent` or `asyncio` for I/O tasks.

---

## 10. Monitoring & Observability

- **ALWAYS** instrument every FastAPI endpoint with response time logging. Use middleware to record `duration_ms` for every request.
- **ALWAYS** track these custom metrics per deployment:
  - LLM call latency (p50, p95, p99)
  - Embedding API call latency
  - Celery queue depth per queue
  - Cache hit rate (LLM cache and embedding cache separately)
  - pgvector query latency by topic
  - Redis memory usage
- **ALWAYS** alert on:
  - API error rate > 1% over a 5-minute window
  - LLM P95 latency > 20 seconds
  - Celery queue depth > 100 for more than 2 minutes
  - Embedding cache hit rate dropping below 50% (indicates duplicate content not being detected)
  - PostgreSQL connection pool exhaustion
- **ALWAYS** use structured JSON logs with `duration_ms`, `endpoint`, `user_id`, `topic_id` (where applicable), and `cache_hit` boolean. This makes performance queries trivial in your log aggregator.
