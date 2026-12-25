# Phase 5 — Genie Agent & Human Approval Audit Report

## 1. Implementation Summary
- **Browser-Session + CSRF Boundary (`0007_browser_sessions`):**
  - Added `browser_sessions` table storing only SHA-256 hashes of session and CSRF tokens (`expires_at > created_at`, `revoked_at`).
  - Added `POST /api/session/login` (issues `HttpOnly; SameSite=Strict` `tg_session` cookie + `csrf_token`), `GET /api/session/me`, and `POST /api/session/logout` (CSRF-protected revocation).
  - Updated `GET /api/orders/confirmations/{id}/review` to require the browser session cookie; updated `POST .../review-nonce` and `POST /api/orders/high-value-approval` to require **both** the browser session cookie **and** `X-CSRF-Token`.
  - Requests carrying **only** an MCP `Authorization: Bearer <token>` header are strictly rejected with **`403 HUMAN_SESSION_REQUIRED`**.
- **Genie Agent & LLM Adapter:**
  - Added provider-independent `LLMProvider` protocol + `GroqLLMProvider` (`httpx`, zero extra SDK deps) in `backend/app/llm.py`.
  - Added `stream_genie_turn()` in `backend/app/agent.py` connecting to `/mcp` via the official Python MCP SDK (`streamablehttp_client` + `ClientSession`), with deterministic offline fallback when `GROQ_API_KEY` is unset.
  - Hard guardrails: `place_order` is stripped from LLM tool schemas and blocked if hallucinated/injected; requires explicit `confirm_order=True` + `confirmation_token` + `idempotency_key`; never sees browser cookies, CSRF tokens, or approval secrets.
  - Added SSE endpoint `POST /api/chat/stream` emitting `tool_start`, `tool_result`, `cart_update`, `preview`, `order_update`, `token`, `error`, and `done`.
- **Frontend Integration (React + Vite + TypeScript + Tailwind):**
  - Configured same-origin Vite proxy (`/api`, `/mcp` → `backend:8000`) so `HttpOnly; SameSite=Strict` cookies operate cleanly in local dev.
  - Implemented profile/session setup, streaming chat with visible MCP tool execution badges, live cart sidebar (showing `allergens_verified=false` caveat), explicit order preview + confirmation button, separate browser-session + CSRF high-value (`> ₹2,000`) approval review card, and order status display.

## 2. Security Tests & Verification Results
- **Frontend build:** `docker compose exec -T frontend npm run build` → exit **`0`** (`tsc --noEmit && vite build`, 29 modules, 2.27s).
- **Backend pytest suite:** `docker compose exec -T backend pytest -v` → exit **`0`**, **`51 passed, 0 failed, 53 warnings in 49.26s`**.
  - `test_agent_sse_multi_turn_ordering_and_explicit_confirm` PASSED (clarification → MCP search → MCP add → preview without auto-order → explicit confirm → `PLACED`).
  - `test_prompt_injected_llm_cannot_auto_place_order` PASSED (injected LLM calling `place_order` blocked with `is_error=True`).
  - `test_browser_session_csrf_and_logout_enforced` PASSED (`HttpOnly` + `SameSite=Strict`, bearer-only rejected `403`, missing CSRF rejected `403`, logout revokes session).
  - `test_high_value_order_requires_separate_rest_approval`, `test_high_value_snapshot_integrity_revalidation_and_concurrency`, and `test_real_mcp_commerce_end_to_end_and_security` PASSED (all verify bearer-only `403`, CSRF-less `403`, concurrent duplicate rejection, and full REST+MCP high-value flow).
- **Alembic current:** `0007_browser_sessions (head)` (migrations `0001`–`0006` untouched).
- **Database integrity:** only `twiggy_genie` exists (zero leaked `_test` DBs); `restaurants=120`, `dishes=3000`.

## 3. Changed File SHA-256 Hashes

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `backend/alembic/versions/0007_browser_sessions.py` | 2,003 | `4268f2310643025da363148bf98fa4de3967e3808d427c73b80f923c4f8cecb5` |
| `backend/app/browser_auth.py` | 4,190 | `dce591551df5a60defbba8144177d62d09dd977170112a39275a331c089b0abc` |
| `backend/app/models.py` | 20,855 | `3173c91fce9d113935a0f6a3c5cb52ebed2a6e6fff2f96518db98da2673a87c8` |
| `backend/app/routers/session.py` | 2,236 | `d3fe5c3776c4398663f6b0e525e37f165ee31a1093819111d1b6d84c19c82ea0` |
| `backend/app/routers/orders.py` | 3,906 | `c4d7795fff09886f410347e8b350c9518a3d23d96ccb1a161874dfe3d7dd3f4c` |
| `backend/app/llm.py` | 2,647 | `34cf109739d965a64b528c049c8ce866f1c497b3be15deb921e42a075edfb112` |
| `backend/app/agent.py` | 14,731 | `4267180b051cba241ed9f6be0dbc59016a14bd1800fbeda90962d067aeed67d3` |
| `backend/app/routers/chat.py` | 2,146 | `71c3200ee26d9e0f1f7c68e974bcf8c2d4ab676ce7e05f3bd4574bc17de74265` |
| `backend/app/main.py` | 2,061 | `c669f894b4306032288290e121e985be8d95318fc9a023c8bfdca734559f78e3` |
| `frontend/vite.config.ts` | 533 | `f843c6201c9f8f0fef895e5606d4663ac814b0f10d5b78d6e8df065acfaf1505` |
| `frontend/src/types.ts` | 1,841 | `e654050c523d22a19964c4a2e64cefd55235d77154563c104d97b04cf06a6905` |
| `frontend/src/App.tsx` | 18,885 | `2336a8bf0fe112261d0fd15841cb358be54fcfbf737d806167503c8c987a207e` |
| `backend/tests/test_phase5_agent_and_human_approval.py` | 10,720 | `82069e474cde23ca671d2a7a2d09f1fd387341f3be9ef9669436d13ebb774be6` |

## 4. Remaining Limitations
- `POST /api/session/login` currently exchanges an eval/user bearer token in local dev/eval mode; production deployment should use interactive user login (password/OAuth/passkey) with `secure=True` cookies over HTTPS.
- `GroqLLMProvider` is implemented and wired via `GROQ_API_KEY`, but automated tests exercise the deterministic offline planner and an injected mock LLM (no live Groq API key in CI).
- End-to-end headless browser UI tests (Playwright/Cypress) and the M6 evaluation harness across all 40 intents are scheduled for Phase 6.
