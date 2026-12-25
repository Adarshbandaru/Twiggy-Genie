# Phase 6 — Security Hardening Audit Report

## 1. Discovered Vulnerabilities & Remediation

| ID | Severity | Vulnerability | Root Cause | Fix Implemented |
| --- | --- | --- | --- | --- |
| V1 | **Critical** | Bearer-only self-approval bypass via `POST /api/session/login` | Accepted unscoped MCP/eval bearer token to mint browser session + CSRF token | Added `access_tokens.scope` (`mcp:commerce` \| `user:interactive`). `/api/eval/token` issues `mcp:commerce` only. `POST /api/session/login` strictly rejects `mcp:commerce` with `403 SCOPE_FORBIDDEN` and sets no cookie. Added independent interactive account auth (`POST /api/auth/register`, `POST /api/auth/login-browser`) with PBKDF2-HMAC-SHA256 (600,000 iterations, random 16-byte salt). |
| V2 | **High** | No cryptographic step-up for `> ₹2,000` approvals | Relied on client-supplied `human_consent=True` boolean | Implemented ES256 WebAuthn/passkey verification (`backend/app/webauthn.py`, using already-installed `cryptography` — zero new deps). Enforces server-generated single-use SHA-256-hashed challenge, `type=="webauthn.get"`, `Origin` allowlist, RP ID SHA-256 hash, `UP` (0x01) + `UV` (0x04) flags, ECDSA P-256 signature, monotonic `sign_count`, and binding to `(user_id, confirmation_id, cart_hash, total_amount)`. |
| V3 | **Medium** | Missing `Origin` validation & hardcoded `secure=False` cookie | `browser_auth.py` skipped `Origin`; `session.py` hardcoded `secure=False` | Enforced strict `BROWSER_ALLOWED_ORIGINS` allowlist on state-changing browser endpoints (`403 ORIGIN_FORBIDDEN`). Added env-driven `COOKIE_SECURE` defaulting `True` when `APP_ENV=production`. |
| V4 | **Medium** | No session rotation or endpoint rate limiting | Sessions had no rotation endpoint or throttling | Added `POST /api/session/rotate` (revokes prior session, issues fresh cookie + CSRF) and sliding-window rate limiter (`backend/app/rate_limit.py`, returns `429 RATE_LIMITED`) on register, login, review-nonce, WebAuthn, and high-value approval endpoints. |
| V5 | **Medium** | Address ownership drift at `place_order` | `delivery_address_id` ownership was not re-verified at placement | `place_order` now verifies `conf.delivery_address_id` still belongs to `user_id`. |
| V6 | **Low** | Malformed LLM tool arguments / uncaught tool errors | `agent.py` passed raw LLM dict args directly | Added `isinstance(tc.arguments, dict)` check and try/except around `session.call_tool` failing closed with `is_error=True`. |

## 2. Before / After Architecture
- **Before (Phase 5):** `Eval/MCP Bearer Token → POST /api/session/login → tg_session + csrf → review → nonce → approve (human_consent=True) → MCP place_order`.
- **After (Phase 6):**
  - **MCP / Eval path:** `POST /api/eval/token` → `scope="mcp:commerce"` → `/mcp` (8 exact tools). **Blocked** (`403 SCOPE_FORBIDDEN` / `403 HUMAN_SESSION_REQUIRED`) from `/api/session/login`, `/api/webauthn/*`, `/review`, `/review-nonce`, and `/high-value-approval`.
  - **Interactive human path:** `POST /api/auth/register` or `/api/auth/login-browser` (email + password) → `tg_session` (`HttpOnly; SameSite=Strict; Secure` in prod) + `X-CSRF-Token` + `Origin` check → WebAuthn passkey enrollment (`/api/webauthn/register/*`) → snapshot review (`GET .../review`) → single-use nonce (`POST .../review-nonce`) → WebAuthn ES256 challenge (`/api/webauthn/approval/options`) → `POST /api/orders/high-value-approval` (verifies assertion & binds to `HighValueApproval`) → MCP `place_order`.

## 3. Migrations
- Added reversible migration **`0008_phase6_security`** (revises `0007_browser_sessions`; `0001`–`0007` untouched):
  - `access_tokens.scope` (`NOT NULL DEFAULT 'mcp:commerce'`, CHECK in `('mcp:commerce', 'user:interactive')`).
  - `users.email` (nullable unique), `users.password_hash` (nullable).
  - `webauthn_credentials` & `webauthn_challenges` tables.
  - `high_value_approvals.credential_id` & `high_value_approvals.verified_by_webauthn`.

## 4. Test Results (Scenarios A–N)
- **Command:** `docker compose exec -T backend pytest -v`
- **Exit code:** **`0`**
- **Result:** **`53 passed, 0 failed, 59 warnings in 57.84s`**
  - `test_A_B_C_M_bearer_only_cannot_login_enroll_or_approve` PASSED (A, B, C, M).
  - `test_D_E_F_G_H_I_J_K_N_webauthn_csrf_origin_replay_concurrency_and_revocation` PASSED (D, E, F, G, H, I, J, K, N).
  - `test_prompt_injected_llm_cannot_auto_place_order` PASSED (L).
  - `test_browser_session_csrf_and_logout_enforced` PASSED.
  - `test_high_value_order_requires_separate_rest_approval` & `test_high_value_snapshot_integrity_revalidation_and_concurrency` PASSED.
  - `test_real_mcp_commerce_end_to_end_and_security` PASSED (all 8 exact MCP tools).
  - All 4 migration tests, catalog tests, auth tests, and seeding tests PASSED.
- **Frontend build:** `tsc --noEmit && vite build` → exit `0` (29 modules, 2.19s).
- **Alembic current:** `0008_phase6_security (head)`.
- **DB integrity:** only `twiggy_genie` exists (zero leaked `_test` DBs after cleaning 2 DBs from earlier cancelled deadlock runs); `restaurants=120`, `dishes=3000`.

## 5. Dependencies & Deployment Requirements
- **Zero new pip or npm packages** (reuses installed `cryptography-51.0.1` and Python stdlib `hashlib.pbkdf2_hmac`).
- **Required production env vars:** `APP_ENV=production`, `COOKIE_SECURE=true`, `BROWSER_ALLOWED_ORIGINS`, `WEBAUTHN_RP_ID`, `WEBAUTHN_ALLOWED_ORIGINS`, `MCP_ALLOWED_HOSTS`, `MCP_ALLOWED_ORIGINS`, `GROQ_API_KEY`.

## 6. Remaining Limitations
- Rate limiter is in-process (sufficient for single-node deployment; use Redis/shared store for multi-worker horizontal scaling).
- Frontend UI (`App.tsx`) retains the Phase 5 layout without redesign per instructions; wiring the browser WebAuthn `navigator.credentials` ceremony and email/password login form in the React UI is a follow-up UI task.
- Tests exercise WebAuthn with real ES256 P-256 keys (not a physical hardware authenticator).

## 7. Changed Security File SHA-256 Hashes

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `backend/alembic/versions/0008_phase6_security_hardening.py` | 5,185 | `22f57b964d692c8e64f76dcf4714ded0a1c7c048cd7018c095f77427d85110c5` |
| `backend/app/config.py` | 1,691 | `517de8d9680beef7676f0a9f70b584857c1e669b491562b8790923379bc921e9` |
| `backend/app/models.py` | 24,214 | `0fe590a9a037f4246f1ad856f977882aee9927517440cf59885276088b87ff34` |
| `backend/app/auth.py` | 5,374 | `9bc87c16ae4d30146c9b2e7f206db6d7b356bc296dbcf990def2eee0c25c6896` |
| `backend/app/browser_auth.py` | 4,632 | `8cba7a8c5a1aaeb30b75863e2ac516b617620687419abd23923e2615b558f133` |
| `backend/app/rate_limit.py` | 1,270 | `72d55c3886f3d937b107248c9bc279e95384be3f7289245b8e4d91ebbf7e2a82` |
| `backend/app/webauthn.py` | 7,825 | `3ff5f6b143c355aab3968bd3347b4c53ee60c4deb3315badc01457b2b54063fe` |
| `backend/app/commerce.py` | 42,381 | `73a2db0dc0016ed51c022ab569f67c8d4162993ec15c3b74e81f35b613b3b980` |
| `backend/app/agent.py` | 15,293 | `fea1c3ca0360a1de623d69ce98dc79238d3868a5df9cf28f307df8637a141790` |
| `backend/app/routers/auth.py` | 1,109 | `d6fbdb4aee5c7269b4f4ff692f6cb1da592e7777039a8d3bd5843e115358d54e` |
| `backend/app/routers/session.py` | 9,539 | `00a61fb054d8fab88fca451b7b0a9831079d7eb6780444c3a1aff66a32722079` |
| `backend/app/routers/webauthn.py` | 4,854 | `8f758c97641ead3d1d8d0d9f4c9b31225a3bec9051c909cdd0cf375282cf1d6f` |
| `backend/app/routers/orders.py` | 5,922 | `0d9142a411f28e9d0f0234d897e07ad1fea0aaaa1b8cf9a1cea23f2e7cb01576` |
| `backend/app/main.py` | 2,119 | `619091a06e7fedc1eb01049f56ce8a0a9e1215ade410a9df37948bfd76cd34ff` |
| `backend/tests/test_phase6_security.py` | 16,640 | `561c630910e187d66c7a2d77ecf056cd56582f30df30080fb4f47855e09950ff` |
