# Phase 6.7 Audit Report — Browser Authentication & WebAuthn Integration

## 1. Scope Completed
Connected the Phase 6 backend authentication and WebAuthn step-up verification architecture to the React frontend without redesigning the UI, weakening security controls, adding mock WebAuthn fallbacks, or introducing new dependencies.

## 2. Files Changed / Created
- `backend/app/routers/session.py` — Updated `POST /api/auth/login-browser` to also issue and return a fresh least-privilege `mcp_token` (`scope="mcp:commerce"`) so returning users can chat with Genie via MCP without granting browser-session minting privileges.
- `backend/app/routers/orders.py` — Added optional `user_handle: str | None = Field(default=None, max_length=512)` to `WebAuthnAssertionPayload` (keeps `strict=True, extra="forbid"`).
- `backend/tests/test_phase6_security.py` — Added `test_login_browser_returns_scoped_mcp_token_and_user_handle_contract` verifying:
  - `POST /api/auth/login-browser` returns `mcp_token` scoped to `mcp:commerce`.
  - That `mcp_token` is rejected on `POST /api/session/login` with `403 SCOPE_FORBIDDEN` and no `tg_session` cookie.
  - `POST /api/orders/high-value-approval` accepts optional `user_handle` (both Base64URL string and `null`) and rejects unknown extra fields with `422`.
- `frontend/src/webauthn.ts` (new) — Pure Base64URL encode/decode, `spkiDerToPem()`, `isWebAuthnSupported()`, `createPasskeyCredential()` (ES256 `alg: -7`, `userVerification: "required"`, `response.getPublicKey()`), and `getPasskeyAssertion()` (`userVerification: "required"`, serializes `credential_id`, `client_data_json`, `authenticator_data`, `signature`, `user_handle`). Fails closed when unsupported; zero mock fallbacks.
- `frontend/src/App.tsx` — Integrated email/password Register and Login tabs (`/api/auth/register`, `/api/auth/login-browser` with `credentials: "include"`), header controls (`Enroll Passkey`, `Rotate Session`, `Logout`), and real WebAuthn step-up ceremony on high-value (> ₹2,000) order review & approval (`GET .../review` → `POST .../review-nonce` → `POST /api/webauthn/approval/options` → `getPasskeyAssertion()` → `POST /api/orders/high-value-approval`).
- `frontend/tests/webauthn.test.mjs` (new) — Zero-dependency Node unit test suite covering Base64URL round-trip, PEM wrapping, fail-closed unsupported-browser behavior, and WebAuthn field serialization.

## 3. SHA-256 Checksums
| File | SHA-256 |
|------|---------|
| `backend/app/routers/session.py` | `803037D1BC8866B6A7188C6590AFFC8C7D8EFFE5376662FC2E25EF6CE1B5C88C` |
| `backend/app/routers/orders.py` | `C6E1BD02F0A7AF8AE8C16F264494E2E5C839D6EAA29A591A9B0EF3C4F435A5F5` |
| `backend/tests/test_phase6_security.py` | `353C40447677AE07BB3CFCBB2D90F4A5EC1F4B0FD9EAD3532426A224E360E8BA` |
| `frontend/src/webauthn.ts` | `69C7517CB075FF8E89A6ACC1EC02A87B68C4A8B51BBE7484382E2123B77E14A4` |
| `frontend/src/App.tsx` | `4935D6771D1768047FD26BD3041EDD19038DEFE8ABE751CBB0417955CA59B595` |
| `frontend/tests/webauthn.test.mjs` | `9009227971B83F6A869D31687DB76E709DCD59E03EB82B0A27F2B8409E8F6443` |

## 4. Verification Results
| Command | Result | Exit Code |
|---------|--------|-----------|
| `docker compose exec -T frontend npm run build` | `tsc --noEmit && vite build` succeeded (`dist/assets/index-ByFeXNjL.js`, 242.73 kB) | `0` |
| `docker compose exec -T frontend node --experimental-strip-types --test tests/webauthn.test.mjs` | **7 passed, 0 failed** (duration 1389 ms) | `0` |
| `docker compose exec -T backend pytest -v` | **54 passed, 0 failed, 59 warnings** (281.85s) | `0` |
| `docker compose exec -T backend alembic current` | `0008_phase6_security (head)` | `0` |
| DB existence & catalog count check (`psql`) | Databases: `postgres`, `twiggy_genie` (0 leaked test DBs). `restaurants=120`, `dishes=3000`. | `0` |

## 5. Unresolved Limitations
1. **No Playwright / virtual WebAuthn authenticator E2E tests:** Playwright is not installed in this environment (`python playwright: False`), so live browser-level passkey ceremonies were **not** executed against Chromium's CDP virtual authenticator. WebAuthn logic is verified via Node unit tests (serialization + fail-closed errors) and backend ES256 cryptographic pytest tests.
2. **Local HTTP cookie flag:** `COOKIE_SECURE` defaults to `false` in local HTTP dev (`http://localhost:5180`); production deployments must run over HTTPS with `COOKIE_SECURE=true` (enforced by env config).
3. **Unchanged prior baselines:** Applied migrations `0001`–`0008`, source dataset (`data/source/` and original ZIP), and the exact 8 MCP tool contracts remain unchanged.
