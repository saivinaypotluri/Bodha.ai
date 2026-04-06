# Testing Rules
# Stack: pytest · pytest-asyncio · httpx · msw · Vitest · Testing Library · Playwright

---

## 1. General Philosophy

- **ALWAYS** follow the testing pyramid: many unit tests, fewer integration tests, fewest E2E tests.
- **NEVER** test implementation details. Test behavior, inputs, and outputs only.
- **ALWAYS** run the full test suite in CI before any merge. Block merges on test failure.
- **NEVER** commit with `--no-verify` to bypass pre-commit hooks.
- **ALWAYS** maintain test coverage above 80% for all service and repository modules. Coverage is measured and reported in CI.
- **ALWAYS** treat a failing test as a blocker, never a warning. If a test is genuinely irrelevant, delete it — never skip it indefinitely.
- **NEVER** write tests that depend on execution order. Every test must be fully isolated and runnable in isolation.

---

## 2. Backend Testing — pytest

### 2.1 Setup

- **ALWAYS** use `pytest` with `pytest-asyncio` and set `asyncio_mode = "auto"` in `pyproject.toml`.
- **ALWAYS** use a dedicated test PostgreSQL database with pgvector installed. Set via `TEST_DATABASE_URL` environment variable. Never run tests against the dev or production DB.
- **ALWAYS** use a dedicated test Redis instance. Never share Redis state with dev environment during tests.
- **ALWAYS** apply migrations fresh before the test session using Alembic `upgrade head` in a session-scoped fixture.
- **ALWAYS** wrap each test in a transaction that rolls back after the test completes. This keeps tests fast and isolated without teardown logic:
  ```python
  @pytest.fixture
  async def db_session(engine):
      async with engine.begin() as conn:
          await conn.run_sync(Base.metadata.create_all)
          async with AsyncSession(conn) as session:
              yield session
              await session.rollback()
  ```

### 2.2 Fixtures

- **ALWAYS** define shared fixtures in `tests/conftest.py`. Feature-specific fixtures go in `tests/{feature}/conftest.py`.
- **ALWAYS** create reusable fixtures for: `admin_user`, `regular_user`, `test_topic`, `test_resource`, `authenticated_client_admin`, `authenticated_client_user`.
- **ALWAYS** use `pytest` fixture scopes correctly:
  - `session` — DB engine, test app instance
  - `function` (default) — DB transactions, test data that must be clean per test
- **ALWAYS** mock external APIs at the fixture level, not inside individual tests:
  ```python
  @pytest.fixture(autouse=True)
  def mock_gemini_embedding(respx_mock):
      respx_mock.post("https://generativelanguage.googleapis.com/...").mock(
          return_value=httpx.Response(200, json={"embedding": {"values": [0.1] * 3072}})
      )
  ```

### 2.3 Unit Tests

- **ALWAYS** unit test every service function in isolation. Mock all repository calls and external API calls.
- **ALWAYS** test these service behaviors:
  - RAG retrieval never crosses topic boundaries (topic_id filter always applied)
  - Chunking produces correct token counts and overlap
  - Embedding cache hit path returns cached vector without calling the API
  - LLM prompt always contains the topic scope instruction
  - Award evaluation triggers on the correct conditions
  - Leaderboard score calculation applies difficulty weights correctly

### 2.4 Integration Tests

- **ALWAYS** test every API endpoint with `httpx.AsyncClient` against the actual FastAPI app with a real test DB.
- **ALWAYS** cover these cases for every protected endpoint:
  | Case | Expected Status |
  |---|---|
  | Valid request, correct role | 200 / 201 |
  | Missing auth token | 401 |
  | Expired auth token | 401 |
  | Valid token, wrong role | 403 |
  | Valid token, no topic access | 403 |
  | Resource not found | 404 |
  | Invalid request body | 422 |
  | Rate limit exceeded | 429 |
- **ALWAYS** test the full ingestion flow end-to-end: upload file → Celery task runs synchronously in tests (use `task_always_eager=True`) → chunks stored → embeddings stored → status becomes `ready`.
- **ALWAYS** test RAG retrieval isolation: create two topics with different resources, query topic A, assert topic B chunks are never in the result set.
- **ALWAYS** test token refresh: expired access token + valid refresh token → new access token issued → original request succeeds.
- **ALWAYS** test refresh token reuse: if a refresh token is used twice, the second use returns `401` and invalidates the family.

### 2.5 What to Test for Each Feature

**Auth**
- Google OAuth callback creates user on first login, retrieves existing user on subsequent logins
- Access token is short-lived (assert expiry claim)
- Refresh token rotation works correctly
- Refresh token reuse invalidates family

**Topics**
- Admin can create, update, delete topics
- Regular user cannot create or delete topics
- Topic access assignment grants access to correct users
- User without topic access cannot read topic content

**Resources**
- Upload accepted file types → ingestion job queued
- Upload rejected file types → 422 immediately
- Upload exceeding max file size → rejected before writing to disk
- File path is never derived from user-supplied filename
- Deletion soft-deletes and excludes chunks from retrieval
- Status polling reflects correct ingestion state transitions

**Ask Mode**
- Answer cites correct source resource
- Out-of-topic question returns explicit scope rejection, not a hallucinated answer
- Conversation history is included in subsequent prompts

**Quiz Mode**
- Questions are only generated from the selected topic's chunks
- Score is calculated correctly
- Correct answer is always included in the response
- Award is granted after qualifying score

**Leaderboard**
- Score is added correctly after quiz completion
- Difficulty weights are applied
- Daily session cap is enforced
- User's own rank is always returned regardless of top-10 cutoff

**Admin Config**
- Config changes are reflected in behavior without restart
- Non-admin cannot access config endpoints

---

## 3. Frontend Testing — Vitest + Testing Library

### 3.1 Setup

- **ALWAYS** use Vitest as the test runner with `jsdom` as the environment.
- **ALWAYS** use `@testing-library/react` and `@testing-library/user-event` (v14+).
- **ALWAYS** use `msw` (Mock Service Worker) to intercept API calls. Define handlers in `src/mocks/handlers.ts`. Never mock Axios or fetch directly.
- **ALWAYS** set up MSW server in `src/mocks/server.ts` and start it in `beforeAll`, reset in `afterEach`, close in `afterAll`.

### 3.2 Component Testing

- **ALWAYS** test user interactions, not component internals. Simulate real user events with `userEvent.click`, `userEvent.type`, `userEvent.selectOptions`.
- **NEVER** access component state, refs, or internal methods directly. Test only what is visible in the DOM.
- **ALWAYS** query elements using accessible selectors in this priority order: `getByRole` → `getByLabelText` → `getByPlaceholderText` → `getByText` → `getByTestId` (last resort only).
- **NEVER** use `getByTestId` as the primary query strategy. Only use `data-testid` attributes for elements with no accessible role or text.
- **ALWAYS** test asynchronous state changes with `waitFor` or `findBy*` queries. Never use arbitrary `setTimeout` in tests.

### 3.3 What to Test

**Auth & Routing**
- Unauthenticated user is redirected to `/login` when accessing a protected route
- Post-login redirect restores the originally requested URL
- Admin-only routes render forbidden message for regular users

**Role-Based Rendering**
- Admin UI elements (delete buttons, config panel, user assignment) are not present in the DOM for regular users
- Topic access restriction hides topic content from unauthorized users

**Forms**
- Required field errors appear when submitting empty form
- Submit button is disabled while mutation is in flight
- Successful submission clears the form and shows a success message
- File type validation rejects unsupported types before upload

**File Upload**
- Accepted file shows upload progress bar
- Rejected file (wrong type, too large) shows error message immediately
- Processing status badge updates from `processing` to `ready`
- Enter mode buttons are disabled while resources are processing

**Ask Mode**
- Sending a message shows a loading indicator
- Response is rendered with a source citation badge
- Out-of-scope response renders a distinct warning callout
- Send button is disabled while a response is loading

**Quiz Mode**
- Difficulty selector and question count are required before generating
- Questions appear one at a time with a progress indicator
- Submitting an answer reveals the correct answer and citation
- Final results screen shows score, breakdown, and any new awards

**Leaderboard**
- Current user's rank is visible even when not in top 10
- Weekly and all-time tab switching works
- Score breakdown tooltip appears on hover

**Pomodoro**
- Timer counts down correctly
- Focus and break modes switch correctly
- Music selector changes audio mode
- Completed session triggers a log API call

### 3.4 Snapshot Testing

- **NEVER** snapshot-test full page components or feature containers.
- **ALWAYS** limit snapshot tests to primitive UI components in `src/components/ui/`: Button, Badge, Input, Skeleton, Modal. These represent visual regressions that matter.
- **ALWAYS** update snapshots intentionally with `vitest --update-snapshots`, not as a reflexive fix for failing tests.

---

## 4. E2E Testing — Playwright

### 4.1 Setup

- **ALWAYS** run E2E tests against the staging environment with a dedicated seeded database. Never against production.
- **ALWAYS** set a global timeout of 10 seconds per action in `playwright.config.ts`. Flaky tests are bugs.
- **ALWAYS** use `test.beforeEach` to log in via a pre-seeded test account using `storageState` to skip OAuth on every test.
- **ALWAYS** run E2E tests in CI on schedule (nightly) and on every release branch push, not on every PR.

### 4.2 Selectors

- **ALWAYS** use `page.getByRole()`, `page.getByLabel()`, and `page.getByText()` selectors.
- **NEVER** use CSS selectors (`.class-name`), XPath, or DOM structure in E2E tests. These break on UI refactors.
- **ALWAYS** add `aria-label` or `role` to elements that lack accessible text specifically for Playwright selectors where needed.

### 4.3 Critical User Journeys to Cover

1. **Admin Setup Flow**
   Admin logs in via Google → creates a topic → uploads a PDF resource → waits for ingestion `ready` status → assigns a regular user to the topic → logs out.

2. **User Ask Mode Flow**
   User logs in → sees only assigned topics → selects topic → enters Ask Mode → asks a topic-relevant question → sees answer with source citation → asks an out-of-scope question → sees scope rejection message.

3. **User Learn Mode Flow**
   User enters Learn Mode → sees module list → opens Module 1 → reads content → completes mini quiz at end of module → Module 2 unlocks → progress persists after page refresh.

4. **User Quiz Mode Flow**
   User enters Quiz Mode → selects Intermediate difficulty, 10 questions → answers all questions → sees score and per-question breakdown → new award toast appears if qualifying score achieved → leaderboard rank updates.

5. **Admin Config Change Flow**
   Admin changes `quiz_max_questions` to 5 → user attempts to generate quiz with 10 questions → question count is capped at 5 → result is correct.

6. **Topic Access Isolation Flow**
   User A is assigned Topic X only → navigates to Topic Y URL directly → is shown forbidden page → cannot access Topic Y content via API (verify with network tab assertion in Playwright).

7. **Pomodoro + Session Log Flow**
   User starts a 25-minute Pomodoro (set to 0.1 min for test) → timer completes → chime plays → session logged → Pomodoro session count increments.

---

## 5. CI Pipeline Rules

- **ALWAYS** run in this order: lint → type check → unit tests → integration tests → build → E2E tests.
- **ALWAYS** cache `pip` dependencies and `node_modules` between CI runs using the lockfile as the cache key.
- **ALWAYS** generate and publish a test coverage report as a CI artifact. Fail the build if coverage drops below 80%.
- **ALWAYS** fail the build on any TypeScript error (`tsc --noEmit`).
- **ALWAYS** fail the build on any ESLint error. Warnings do not block merge.
- **NEVER** merge to `main` without a passing CI run. Branch protection must enforce this.
