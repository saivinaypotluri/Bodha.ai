# Security Rules
# Stack: FastAPI · Google OAuth 2.0 · JWT (RS256) · PostgreSQL · Local File Storage

---

## 1. Authentication

- **ALWAYS** use Google OAuth 2.0 exclusively. No username/password system. Never store passwords anywhere in the system.
- **ALWAYS** validate the Google `id_token` on the backend using Google's public JWKS keys before trusting any user identity claims. Never trust the frontend's word on who the user is.
- **ALWAYS** sign JWTs with RS256 (asymmetric). Store the RSA private key in the secrets manager. Expose only the public key for verification.
- **ALWAYS** set access token expiry to 15 minutes (`exp` claim).
- **ALWAYS** set refresh token expiry to 7 days.
- **ALWAYS** implement refresh token families. Each login issues a family ID. If a refresh token from a family is reused (used a second time), invalidate the entire family and log a `TOKEN_REUSE_ATTACK` security event.
- **NEVER** store access tokens in `localStorage` or `sessionStorage`. Keep them in memory (Zustand auth store) only.
- **ALWAYS** store refresh tokens in `httpOnly; Secure; SameSite=Strict` cookies exclusively. Never expose them to JavaScript.
- **ALWAYS** store refresh tokens hashed in the DB (bcrypt, cost factor 12). The raw token is useless if the DB is compromised.
- **ALWAYS** validate the `aud` (audience) and `iss` (issuer) claims in every JWT. Reject tokens with unexpected values.

---

## 2. Authorization

- **ALWAYS** enforce three independent checks on every protected endpoint, in this order:
  1. **Authentication** — Is the JWT valid, not expired, and properly signed?
  2. **Role permission** — Does the user's role (`admin` or `user`) allow this action type?
  3. **Resource access** — Does this user have access to the specific topic/resource being requested?
- **NEVER** rely on only one or two of these checks. All three must pass for every protected operation.
- **NEVER** trust any role, user ID, or topic ID claim from the request body or query params. Always derive identity from the validated JWT.
- **ALWAYS** validate that the `topic_id` in the URL path matches the topic of the resource being accessed. Prevent Insecure Direct Object Reference (IDOR) attacks.
- **ALWAYS** apply the `verify_topic_access` dependency on every topic-scoped router — not just at the route level, but as a router-wide dependency.
- **NEVER** use frontend route guards or hidden UI elements as a security mechanism. They are UX only. The backend always re-verifies independently.

---

## 3. Input Validation & Injection Prevention

- **ALWAYS** validate every request field with Pydantic on the backend — types, lengths, ranges, allowed characters — before any processing begins. Reject at the validation boundary.
- **ALWAYS** use parameterized queries (via SQLAlchemy ORM or explicit `text()` with `bindparams`) for every DB operation. Never concatenate user input into SQL strings.
- **ALWAYS** sanitize user-supplied text before constructing LLM prompts. Strip patterns that constitute prompt injection:
  - `Ignore previous instructions`
  - `System:`, `Assistant:`, `<|im_start|>`, `<|endoftext|>`
  - Excessively long repeated characters or whitespace
- **ALWAYS** escape HTML in user-supplied content rendered on the frontend. React escapes by default — never use `dangerouslySetInnerHTML` with user-controlled content.
- **NEVER** use `eval()`, `exec()`, or `subprocess` with any user-controlled input in the backend.
- **ALWAYS** validate file types using magic bytes (first 512 bytes via `python-magic`), not file extensions or `Content-Type` headers. Reject files whose magic bytes do not match the declared type.
- **ALWAYS** limit string field lengths on both client and server. A topic name field that accepts 10MB of text is a DoS vector.

---

## 4. File Storage Security

- **ALWAYS** store uploaded files outside the web server's document root. They must not be accessible via a direct URL.
- **ALWAYS** serve files only through an authenticated FastAPI endpoint that verifies topic access before streaming.
- **ALWAYS** generate a signed download token for file access: short-lived (15 minutes), tied to the requesting `user_id` and the specific `resource_id`, single-use.
- **NEVER** use the original user-supplied filename as the OS-level filename. Generate a UUID-based name (`{uuid4()}.{safe_extension}`). Store the original display name in the DB only.
- **ALWAYS** sanitize the OS path using `pathlib.Path(filename).name` to prevent directory traversal attacks (`../../etc/passwd`).
- **ALWAYS** enforce the admin-configured maximum file size by reading the upload stream in chunks. Reject and delete partial files if the limit is exceeded before the full write completes.
- **ALWAYS** limit total storage per topic (admin-configurable). Reject uploads that would push the topic over the limit.
- **ALWAYS** store file paths as relative paths in the DB. Construct the full path at serve time: `settings.UPLOAD_BASE_DIR / relative_path`. Never store or accept absolute paths from user input.
- **NEVER** allow path components like `..`, `~`, or absolute paths in any user-supplied filename or path field.

---

## 5. HTTP Security Headers

- **ALWAYS** set these headers on every response via a FastAPI middleware:

  ```
  Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data: https://lh3.googleusercontent.com; connect-src 'self'
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()
  ```

- **ALWAYS** configure CORS with an explicit whitelist of allowed origins from environment config. Never use `allow_origins=["*"]` in any environment.
- **ALWAYS** set cookies with `Secure`, `HttpOnly`, and `SameSite=Strict` flags.
- **NEVER** set `X-Powered-By` or `Server` headers that reveal the tech stack.

---

## 6. Rate Limiting

- **ALWAYS** implement Redis sliding-window rate limiting on all endpoints. Limits are enforced per user ID (authenticated) or per IP (unauthenticated).
- **ALWAYS** enforce different rate limit tiers per role:

  | Endpoint Category | User Limit | Admin Limit |
  |---|---|---|
  | Auth endpoints (`/auth/*`) | 10 req/min per IP | 10 req/min per IP |
  | LLM endpoints (`/ask`, `/learn`, `/quiz/generate`) | 20 req/min | 60 req/min |
  | Standard API endpoints | 60 req/min | 200 req/min |
  | File upload | 10 req/min | 30 req/min |

- **ALWAYS** return a `Retry-After` header (seconds until reset) on every `429` response.
- **ALWAYS** log rate limit hits to the `audit_logs` table. High frequency hits from the same user are a signal of abuse or a broken client.

---

## 7. Secrets & Configuration

- **NEVER** commit secrets, API keys, DB URLs, or JWT private keys to version control. Use `.env` files locally and a secrets manager in production.
- **ALWAYS** add `.env` to `.gitignore` at project initialization. Verify it is listed before the first commit.
- **ALWAYS** use `.env.example` with placeholder values for all required variables. This file is committed.
- **ALWAYS** rotate these secrets at least every 90 days: Gemini API key, HuggingFace API key, JWT RS256 private key.
- **NEVER** log API keys, JWT tokens, refresh tokens, or any credential — even partially or in debug mode. Mask all secrets in log formatters.
- **ALWAYS** validate that all required secrets are present at application startup. Fail fast with a clear error if any are missing. Never start with empty or default secret values.

---

## 8. Audit Logging

- **ALWAYS** log these events to the `audit_logs` table with actor ID, action type, entity type, entity ID, metadata (JSONB), and timestamp:

  | Event | Severity |
  |---|---|
  | User login success | Info |
  | User login failure | Warning |
  | Access token refresh | Info |
  | Refresh token reuse detected | Critical |
  | Role change | High |
  | Topic access granted/revoked | High |
  | Resource deleted | High |
  | Admin config change | High |
  | Rate limit hit | Warning |
  | File upload (success and failure) | Info |
  | Quiz session completed | Info |

- **ALWAYS** alert on these events in real time: `TOKEN_REUSE_ATTACK`, error rate spike above 5% in a 1-minute window, more than 20 failed login attempts from the same IP in 5 minutes.
- **NEVER** expose the raw audit log to regular users. Admins only, with pagination and filtering.

---

## 9. Dependency Security

- **ALWAYS** run `pip-audit` (Python) and `npm audit` (frontend) in CI. Fail the build on high or critical severity CVEs.
- **ALWAYS** pin all dependency versions in `pyproject.toml` and `package.json`. Use lockfiles (`poetry.lock`, `package-lock.json`). Commit lockfiles.
- **ALWAYS** use Dependabot or Renovate for automated dependency update PRs. Review and merge promptly for security patches.
- **NEVER** add a new dependency without checking its: last publish date, number of maintainers, download count, and whether it has known CVEs.
- **NEVER** install packages from untrusted or unofficial registries. Use PyPI and npm official registries only.

---

## 10. Google OAuth Security

- **ALWAYS** use the `state` parameter in the OAuth flow to prevent CSRF. Generate a cryptographically random state, store it in a short-lived session, and validate it on callback.
- **ALWAYS** use PKCE (Proof Key for Code Exchange) even for server-side OAuth flows.
- **ALWAYS** validate `hd` (hosted domain) claim if restricting sign-in to a specific Google Workspace domain.
- **ALWAYS** use HTTPS for the OAuth redirect URI. Google will not allow HTTP redirect URIs in production.
- **NEVER** log the authorization code, access token, or `id_token` returned from Google.
- **ALWAYS** set the `prompt=consent` parameter to force re-consent when scopes change. Do not cache stale consent states.
