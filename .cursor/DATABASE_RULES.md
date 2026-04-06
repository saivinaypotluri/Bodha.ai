# Database Rules
# Stack: PostgreSQL 16 · pgvector · SQLAlchemy 2.0 Async · asyncpg · Alembic · Redis

---

## 1. Schema Design

- **ALWAYS** use `UUID` as primary key with `DEFAULT gen_random_uuid()`. Never use sequential integer IDs for resources exposed in the API — sequential IDs enable IDOR enumeration attacks.
- **ALWAYS** add `created_at TIMESTAMPTZ DEFAULT NOW()` and `updated_at TIMESTAMPTZ DEFAULT NOW()` to every table. Auto-update `updated_at` via a trigger, never manually.
- **ALWAYS** use soft deletes: `deleted_at TIMESTAMPTZ DEFAULT NULL`. Never hard-delete user data. Apply `WHERE deleted_at IS NULL` to every query as a baseline filter.
- **ALWAYS** define explicit foreign key constraints with `ON DELETE RESTRICT` unless the relationship genuinely requires cascade. Default to restrict to prevent accidental orphan deletion.
- **ALWAYS** use `TIMESTAMPTZ` (timezone-aware) for every timestamp column. Never use `TIMESTAMP WITHOUT TIME ZONE`.
- **NEVER** use generic column names like `data`, `info`, `value`, `metadata` alone. Be explicit: `file_path`, `chunk_text`, `embedding_vector`, `config_value`.
- **ALWAYS** add a `CHECK` constraint on enum-like columns to enforce valid values at the DB level, not just the application level:
  ```sql
  status VARCHAR NOT NULL CHECK (status IN ('pending', 'processing', 'ready', 'failed'))
  role VARCHAR NOT NULL CHECK (role IN ('admin', 'user'))
  modality VARCHAR NOT NULL CHECK (modality IN ('text', 'pdf', 'image', 'audio', 'video', 'document'))
  ```
- **NEVER** store computed values that can be derived from other columns (e.g., `full_name = first + last`). Compute them at query time or in the application layer.

---

## 2. Tables Reference

```sql
-- Core identity
users (
  id UUID PK, google_id VARCHAR UNIQUE NOT NULL, email VARCHAR UNIQUE NOT NULL,
  name VARCHAR, avatar_url VARCHAR, role VARCHAR CHECK(role IN ('admin','user')),
  created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ
)

-- Topic management
topics (
  id UUID PK, name VARCHAR(100) NOT NULL, description TEXT,
  created_by UUID FK→users, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ
)

-- Per-topic user access (many-to-many)
topic_user_access (
  topic_id UUID FK→topics, user_id UUID FK→users,
  granted_by UUID FK→users, granted_at TIMESTAMPTZ,
  PRIMARY KEY (topic_id, user_id)
)

-- Knowledge base resources
resources (
  id UUID PK, topic_id UUID FK→topics, name VARCHAR(255) NOT NULL,
  file_path VARCHAR NOT NULL, file_type VARCHAR NOT NULL, modality VARCHAR NOT NULL,
  status VARCHAR CHECK(status IN ('pending','processing','ready','failed')),
  created_by UUID FK→users, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ
)

-- Chunked content with embeddings
resource_chunks (
  id UUID PK, resource_id UUID FK→resources, topic_id UUID FK→topics,
  chunk_index INTEGER NOT NULL, chunk_text TEXT NOT NULL,
  embedding vector(3072) NOT NULL, created_at TIMESTAMPTZ
)

-- Embedding deduplication cache
embedding_cache (
  content_hash CHAR(64) PK,  -- SHA-256 hex
  embedding vector(3072) NOT NULL,
  created_at TIMESTAMPTZ
)

-- Quiz sessions and answers
quiz_sessions (
  id UUID PK, user_id UUID FK→users, topic_id UUID FK→topics,
  difficulty VARCHAR CHECK(difficulty IN ('beginner','intermediate','advanced')),
  total_questions INTEGER, score INTEGER, completed_at TIMESTAMPTZ, created_at TIMESTAMPTZ
)

quiz_answers (
  id UUID PK, session_id UUID FK→quiz_sessions,
  question_text TEXT NOT NULL, user_answer TEXT, correct_answer TEXT NOT NULL,
  is_correct BOOLEAN NOT NULL, source_chunk_id UUID FK→resource_chunks, created_at TIMESTAMPTZ
)

-- Awards
awards (
  id UUID PK, user_id UUID FK→users, topic_id UUID FK→topics NULL,
  award_type VARCHAR NOT NULL, earned_at TIMESTAMPTZ
)

-- Pomodoro sessions
pomodoro_logs (
  id UUID PK, user_id UUID FK→users, topic_id UUID FK→topics NULL,
  session_type VARCHAR CHECK(session_type IN ('focus','break')),
  duration_minutes INTEGER NOT NULL, completed_at TIMESTAMPTZ
)

-- Leaderboard event log (source of truth; Redis is derived)
leaderboard_events (
  id UUID PK, user_id UUID FK→users, topic_id UUID FK→topics,
  score_delta NUMERIC NOT NULL, reason VARCHAR NOT NULL, created_at TIMESTAMPTZ
)

-- Admin-configurable system parameters
system_config (
  key VARCHAR PK, value JSONB NOT NULL,
  updated_by UUID FK→users, updated_at TIMESTAMPTZ
)

-- Audit trail
audit_logs (
  id UUID PK, actor_id UUID FK→users NULL,
  action VARCHAR NOT NULL, entity_type VARCHAR, entity_id UUID,
  metadata JSONB, ip_address INET, created_at TIMESTAMPTZ
)

-- Refresh token families (security)
refresh_tokens (
  id UUID PK, user_id UUID FK→users, family_id UUID NOT NULL,
  token_hash VARCHAR NOT NULL, used BOOLEAN DEFAULT FALSE,
  expires_at TIMESTAMPTZ, created_at TIMESTAMPTZ
)
```

---

## 3. pgvector Rules

- **ALWAYS** use `vector(3072)` for Gemini Embedding 2's default output. If using MRL-reduced dimensions (1536 or 768), choose one at project start and never mix dimension sizes in the same column.
- **ALWAYS** create an `ivfflat` index on the `resource_chunks.embedding` column with cosine distance:
  ```sql
  CREATE INDEX ON resource_chunks
  USING ivfflat (embedding vector_cosine_ops)
  WITH (lists = 100);
  ```
- **ALWAYS** set `lists` to `ceil(sqrt(total_rows))`. Start with 100 and recalculate when chunk count grows significantly.
- **ALWAYS** set `ivfflat.probes` at query time for better recall:
  ```sql
  SET ivfflat.probes = 10;
  ```
- **ALWAYS** filter by `topic_id` BEFORE the vector similarity operation using a CTE or subquery. Pre-filtering reduces the search space and enforces topic isolation:
  ```sql
  WITH topic_chunks AS (
    SELECT id, chunk_text, embedding
    FROM resource_chunks
    WHERE topic_id = :topic_id AND deleted_at IS NULL
  )
  SELECT id, chunk_text, 1 - (embedding <=> :query_vector) AS similarity
  FROM topic_chunks
  ORDER BY embedding <=> :query_vector
  LIMIT :k;
  ```
- **NEVER** run vector similarity queries without the `topic_id` filter. This is both a security and a performance requirement.
- **ALWAYS** rebuild the ivfflat index when the total chunk count grows by more than 20% since the last index build. Schedule as a maintenance Celery task.
- **ALWAYS** normalize vectors to unit length before storing if using cosine similarity. Consistent normalization ensures accurate distance calculations.

---

## 4. Indexing

- **ALWAYS** index every foreign key column. PostgreSQL does not do this automatically.
- **ALWAYS** create partial indexes on soft-deleted tables to keep queries fast:
  ```sql
  CREATE INDEX idx_resources_topic_active ON resources (topic_id) WHERE deleted_at IS NULL;
  CREATE INDEX idx_chunks_topic_active ON resource_chunks (topic_id, resource_id) WHERE deleted_at IS NULL;
  ```
- **ALWAYS** create a composite primary key `(topic_id, user_id)` on `topic_user_access`. Also index `user_id` alone for reverse lookups.
- **ALWAYS** create a GIN index on `chunk_text` for full-text search (used in hybrid retrieval):
  ```sql
  CREATE INDEX idx_chunks_fts ON resource_chunks
  USING gin(to_tsvector('english', chunk_text));
  ```
- **ALWAYS** create unique indexes for natural unique keys:
  ```sql
  CREATE UNIQUE INDEX ON users (google_id);
  CREATE UNIQUE INDEX ON users (email) WHERE deleted_at IS NULL;
  CREATE UNIQUE INDEX ON system_config (key);
  ```
- **ALWAYS** create an index on `leaderboard_events (topic_id, user_id, created_at)` for efficient daily cap enforcement and score aggregation.
- **NEVER** add an index without running `EXPLAIN ANALYZE` first to confirm it will be used. Over-indexing slows write throughput.
- **ALWAYS** check for index bloat monthly using `pg_stat_user_indexes` and `REINDEX` when bloat is significant.

---

## 5. Migrations (Alembic)

- **ALWAYS** generate migrations with:
  ```bash
  alembic revision --autogenerate -m "descriptive_snake_case_name"
  ```
  Review the generated script before applying. Autogenerate misses some DDL (check constraints, custom types, GIN indexes) — add them manually.
- **ALWAYS** write both `upgrade()` and `downgrade()` functions for every migration. Migrations without a working `downgrade()` are blocked in code review.
- **NEVER** modify a migration file after it has been applied to any shared environment. Create a new corrective migration instead.
- **ALWAYS** test every migration on a copy of the staging database before applying to production.
- **NEVER** perform destructive schema changes in a single migration. Use a phased approach:
  1. Make the column nullable (deploy)
  2. Migrate data (deploy)
  3. Drop the old column in a separate migration (deploy)
- **ALWAYS** name migration files descriptively: `2024_01_15_001_add_pgvector_index_to_chunks.py`, not `abc123_auto.py`.
- **ALWAYS** run `alembic upgrade head` as part of the application startup in production, with a distributed lock to prevent concurrent migrations on multi-instance deployments.

---

## 6. SQLAlchemy Query Rules

- **ALWAYS** use `AsyncSession` with `async with session.begin()` for all transactional operations.
- **ALWAYS** use `select()` with explicit column selection when fetching large tables. Never `SELECT *` in production queries:
  ```python
  stmt = select(Resource.id, Resource.name, Resource.status).where(
      Resource.topic_id == topic_id,
      Resource.deleted_at.is_(None)
  )
  ```
- **ALWAYS** paginate all list queries. Default page size 20, maximum 100. Use cursor-based pagination (by `created_at` + `id`) for large datasets, not `OFFSET`:
  ```python
  # Cursor-based: efficient at any page depth
  .where(Resource.created_at < cursor_timestamp).limit(page_size)
  # NOT offset-based: slow and inconsistent on large tables
  .offset(page * page_size)
  ```
- **NEVER** use lazy loading (`lazy="select"`) for relationships. Always use `joinedload` or `selectinload` explicitly to prevent N+1 queries:
  ```python
  stmt = select(Topic).options(selectinload(Topic.resources))
  ```
- **ALWAYS** use the `RETURNING` clause on `INSERT` and `UPDATE` to get the resulting row without a second round-trip:
  ```python
  stmt = insert(Resource).values(...).returning(Resource)
  result = await session.execute(stmt)
  new_resource = result.scalar_one()
  ```
- **ALWAYS** apply the soft-delete filter as a default query option using SQLAlchemy's `with_loader_criteria` or explicit `.where(Model.deleted_at.is_(None))` on every query. Never rely on callers to remember this filter.

---

## 7. Connection Management

- **ALWAYS** use `asyncpg` as the async PostgreSQL driver.
- **ALWAYS** configure the connection pool:
  ```python
  engine = create_async_engine(
      DATABASE_URL,
      pool_size=10,
      max_overflow=20,
      pool_timeout=30,
      pool_recycle=1800,  # Recycle connections every 30 min
      pool_pre_ping=True  # Detect stale connections before use
  )
  ```
- **ALWAYS** use `pool_pre_ping=True` to prevent errors from stale connections after network interruptions.
- **NEVER** open a DB connection at module import time. Always use FastAPI's `Depends(get_db)` dependency:
  ```python
  async def get_db() -> AsyncGenerator[AsyncSession, None]:
      async with AsyncSessionLocal() as session:
          yield session
  ```
- **ALWAYS** close the session after the request using the `yield` pattern above. Never manually manage session lifecycle in route handlers.

---

## 8. Redis Rules

- **ALWAYS** use Redis for: session storage, rate limiter state, LLM response cache, leaderboard sorted sets, Celery broker and result backend, system config cache.
- **ALWAYS** set TTLs on every Redis key. No key should live forever:
  | Key Type | TTL |
  |---|---|
  | LLM response cache | 1 hour |
  | System config cache | 5 minutes |
  | Rate limiter window | 1 minute |
  | Signed file download token | 15 minutes |
- **ALWAYS** use hierarchical Redis key namespacing: `lms:{env}:{entity}:{id}`:
  ```
  lms:prod:leaderboard:topic:{topic_id}
  lms:prod:llm_cache:{hash}
  lms:prod:rate_limit:user:{user_id}:{endpoint}
  lms:prod:config:system
  lms:prod:file_token:{token_hash}
  ```
- **ALWAYS** use Redis Sorted Sets for leaderboards: one set per topic keyed by `lms:prod:leaderboard:topic:{topic_id}`. Score is the composite leaderboard score. Member is `user_id`.
- **NEVER** store sensitive data (tokens, embeddings, file contents) in Redis unencrypted. Redis is a cache, not a secure vault. Store IDs and lightweight metadata only.
- **ALWAYS** use Redis pipelines for multiple related commands to reduce round-trips:
  ```python
  async with redis.pipeline() as pipe:
      pipe.zadd(leaderboard_key, {user_id: score})
      pipe.expire(leaderboard_key, 86400 * 30)
      await pipe.execute()
  ```
- **ALWAYS** handle Redis connection failures gracefully. The application must degrade (serve from DB, skip cache) rather than crash when Redis is unavailable — except for rate limiting, which must fail closed (deny the request) on Redis failure to prevent abuse.

---

## 9. Backup & Maintenance

- **ALWAYS** schedule automated `pg_dump` backups daily. Retain for 30 days minimum.
- **ALWAYS** enable WAL archiving for point-in-time recovery. Test a full restore monthly.
- **ALWAYS** run `VACUUM ANALYZE` on a schedule via `pg_cron` or a Celery maintenance task. Focus on high-write tables: `resource_chunks`, `audit_logs`, `leaderboard_events`.
- **ALWAYS** monitor table bloat monthly using `pgstattuple`. Schedule `REINDEX` when index bloat exceeds 30%.
- **ALWAYS** run `ANALYZE` after bulk inserts (e.g., after ingesting a large resource with many chunks). Stale statistics cause the query planner to make bad index choices.
- **ALWAYS** monitor `pg_stat_statements` for slow queries (> 500ms). Alert and optimize before they impact users.
