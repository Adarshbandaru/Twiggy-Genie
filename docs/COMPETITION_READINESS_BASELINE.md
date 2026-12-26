# Twiggy Genie — Phase 0 Competition Readiness Baseline

**Date:** 2026-12-26
**Mode:** READ-ONLY Phase 0 baseline. Zero application code modified.
**Infrastructure constraint:** ₹0 budget. No SpannerCG, no paid cloud services, no production deployment performed.

---

## 1. Environment & Repository Baseline

- **Branch:** `main` (latest commit `95f820c` — `feat(twiggy): hardening, design system, cart management, and 3-step onboarding`).
- **Working tree:** Dirty with uncommitted Order History, M6 evaluation, README/ARCHITECTURE, and frontend changes (`19` modified tracked files, `9` untracked files; preserved untouched).
- **Running Docker services:**
  - `twiggygenie-db-1` (`postgres:16-alpine`, `5433:5432`) — healthy
  - `twiggygenie-backend-1` (`8010:8000`) — healthy (`GET /health` → `{"status":"ok","database":"connected"}`)
  - `twiggygenie-frontend-1` (`5180:5173`) — running
- **Exact 8 MCP tools (verified in `backend/app/mcp_server.py`):** `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- **LLM provider:** `deterministic-fallback` (`GROQ_API_KEY` not configured locally).

---

## 2. Competition Requirements Baseline (Weighted by Scoring Priority)

| Req ID | Category (Pts) | Existing Implementation | Source Files & Functions | Existing Test Evidence | Browser / MCP Evidence | Status | Priority | Smallest Required Next Action |
|---|---|---|---|---|---|---|---|---|
| **MCP-01** | MCP integration (20) | Remote Streamable HTTP `/mcp` via official Python MCP SDK, DNS rebinding protection | `backend/app/mcp_server.py` (`create_mcp_server`, `MCPBearerAuthMiddleware`) | `test_mcp.py`, `test_mcp_commerce.py` | Internal HTTP client verified; external MCP Inspector / Claude / Cursor not yet run | **PARTIAL** | P0 | Phase 2: Verify via MCP Inspector / external MCP client & document setup |
| **MCP-02** | MCP integration (20) | Exact 8 tools & typed schemas | `backend/app/mcp_server.py` | `test_cart_api.py::test_mcp_tool_count_unchanged` | Local `/mcp` calls pass | **VERIFIED** | P0 | Maintain unchanged |
| **AGT-01** | AI Agent (20) | SSE `/api/chat/stream` + `stream_genie_turn()` + Groq adapter + deterministic fallback | `backend/app/agent.py`, `backend/app/llm.py`, `backend/app/routers/chat.py` | `test_phase5_agent_and_human_approval.py` | Genie chat + tool trace verified in Stage 3 QA | **PARTIAL** | P0 | Phase 3: Test multi-turn edits, ambiguity, corrections, and live Groq vs fallback |
| **COM-01** | Commerce API (15) | Cart CRUD (`add_to_cart`, `PATCH/DELETE /api/cart*`), `preview_order`, `place_order`, `track_order`, `cancel_order`, Decimal math, snapshots | `backend/app/commerce.py`, `backend/app/routers/cart.py`, `backend/app/routers/orders.py` | `test_commerce.py` (incl. 2 history tests), `test_cart_api.py`, `test_address_and_eta.py` | Full cart + order + history E2E passed (`recording_10..13.mp4`) | **VERIFIED** | P0 | Phase 1: Confirm clean Welcome copy & no regressions |
| **COM-02** | Commerce API (15) | Order History (`GET /api/orders`, `GET /api/orders/{order_id}`) + detail modal + tracking link | `backend/app/routers/orders.py`, `frontend/src/screens/OrderHistoryScreen.tsx`, `frontend/src/App.tsx` | `test_commerce.py -k history` (2 passed) | Desktop `1280×800` & Mobile `390×844` E2E passed (`404` cross-user) | **VERIFIED** | P1 | Maintain |
| **UI-01** | Engineering / UX (10) | `WelcomeScreen.tsx` displays hardcoded `"Nut-free profile active"` (line 55) and fake `monthlySpent = 3420` / `monthlyBudget = 6000` (lines 33–34) | `frontend/src/screens/WelcomeScreen.tsx` | NONE | Observed directly in `qa-hist-2026` E2E | **FAIL** | P1 | **Phase 1:** Replace hardcoded copy with live `profile` & real order state |
| **GRD-01** | Guardrails & safety (15) | Fail-closed diet & allergen policy (`Bhel Puri`, `Peanut Chikki` caveats), closed-restaurant check, confirmation hash/TTL/single-use, idempotency fingerprint, WebAuthn HV approval (>₹2,000), prompt-injection defense | `backend/app/commerce.py`, `backend/app/caveats.py`, `backend/app/webauthn.py`, `backend/app/routers/orders.py` | `test_catalog.py`, `test_commerce.py`, `test_phase5_*`, `test_phase6_security.py` | Virtual authenticator passed in Stage 2 | **VERIFIED** | P0 | Phase 4: Execute all 16 adversarial scenarios in one report |
| **AUT-01** | Auth & data (10) | PBKDF2 interactive auth, scoped tokens (`mcp:commerce` vs `user:interactive`), HttpOnly cookie + CSRF + Origin, `POST /api/eval/token`, `120` restaurants / `3,000` dishes | `backend/app/auth.py`, `backend/app/browser_auth.py`, `backend/app/routers/session.py`, `backend/app/routers/auth.py` | `test_auth_and_profiles.py`, `test_phase6_security.py`, `test_seeding.py`, `test_migrations.py` | Onboarding + logout/re-login E2E passed | **VERIFIED** | P0 | Maintain (`AUTH-006` in-memory `mcpToken` reload behavior remains intentional) |
| **EVL-01** | Evaluation framework (10) | M6 evaluation harness & triage (`53` intents: `19 PASS`, `12 FAIL`, `22 NOT_VERIFIABLE`, `0` violations, `1.17` calls/task, `720.18 ms` avg, `deterministic-fallback`, cost unavailable) | `scripts/evaluate_m6.py`, `docs/M6_EVALUATION_REPORT.md`, `docs/M6_FAILURE_TRIAGE.md` | `backend/tests/test_m6_evaluation_harness.py` | M6.1 historical run recorded; M6.3 fallback fixes not yet re-run across all 53 intents | **PARTIAL** | P1 | Phase 5: Validate harness & re-run full 53-intent suite once |
| **ENG-01** | Engineering quality (10) | Security headers, CSP, rate limiting, prod HTTPS config check, `Dockerfile`, `npm ci`, zero npm vulns, WebP (`-85%`) | `backend/app/main.py`, `backend/app/config.py`, `backend/app/rate_limit.py`, `Dockerfile` | `test_stage1_security_hardening.py`, `test_deployment_routing.py`, 25 frontend tests | Local container health `200`, `0` CSP violations | **PARTIAL** | P1 | Phase 6: Final regression gate & prod Docker image rebuild; Phase 7: submission docs |
| **DEP-01** | Submission readiness | Public HTTPS deployment URL & external evaluator onboarding | `docs/SUBMISSION_READINESS_REPORT.md`, `docs/PHASE_7_DEPLOYMENT_ASSESSMENT.md` | NONE | Local only (`localhost:5180` / `8010`) | **NOT_VERIFIABLE** | P1 | Phase 7: Prepare submission package; deploy only on explicit approval |

---

## 3. Verified vs Known Unverified Risks

- **Known defect to fix in Phase 1:** `frontend/src/screens/WelcomeScreen.tsx` lines 33–34 and 55 display hardcoded `"Nut-free profile active"` and fake `₹3,420.00 of ₹6,000.00` dining budget regardless of the authenticated user's real profile and orders.
- **Known M6 evidence gap:** Last full M6 run (`docs/M6_EVALUATION_REPORT.md`) stands at **`19 PASS / 12 FAIL / 22 NOT_VERIFIABLE`** (deterministic fallback, cost unavailable). The earlier `53/53` claim must NOT be advertised.
- **Known external gap:** External MCP Inspector / Claude / Cursor connectivity has not yet been demonstrated against `/mcp`, and no public HTTPS deployment exists yet.
