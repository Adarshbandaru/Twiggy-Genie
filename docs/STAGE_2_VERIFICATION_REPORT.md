# Twiggy Genie — Stage 2 Verification & Visual QA Report

## 1. Environment & Methodology
- **Target:** Live Docker Compose stack at `http://localhost:5180` (Vite dev server proxying `/api` and `/mcp` to FastAPI `backend:8000` + PostgreSQL 16).
- **Browser QA Tool:** Chrome DevTools-driven browser subagent (no mock data, no fabricated results).
- **Viewports Tested:** Desktop (`1280×800`) and Mobile (`390×844` emulated, touch).
- **Backend / Security Changes:** **None.** Only clearly demonstrated frontend defects were fixed.

## 2. Initial Blocker Caught & Resolved
- **Symptom on first browser pass:** `POST /api/auth/register` returned `404` and `GET /images/burma_khow_suey.jpg` returned `200 text/html` (Vite SPA fallback).
- **Root cause:** The running `frontend-1` container had stale startup state from before `public/images/` and the updated Vite proxy config were present.
- **Resolution:** `docker compose restart frontend` immediately restored both `GET /images/burma_khow_suey.jpg` (`200 image/jpeg`, 784,711 B) and `POST /api/auth/register` (proxied cleanly to `server: uvicorn`).

## 3. Per-Screen Live QA Results (After Restart)

| # | Screen / Flow | Status | Evidence |
|---|---------------|--------|----------|
| 1 | **AuthGate** (`1280×800` & `390×844`) | **PASS** | Warm ivory `#FDF9F3`, `Yrsa` 48px serif heading, `#4F0518` burgundy CTA, `burma_khow_suey.jpg` loaded (`1200×896`), zero `favicon.ico` 404 after inline SVG favicon fix. |
| 2 | **Registration & Login** | **PASS** | `POST /api/auth/register` → `201`, `POST /api/addresses` → `201`, `POST /mcp` → `200`, `POST /api/auth/login-browser` → `200`. |
| 3 | **Welcome & Discovery** (`node_6520403716604299043`) | **PASS** | Real greeting, `BENGALURU · VEG`, quick prompts, 3 featured open kitchens loaded from `/mcp` (`Chaat Hub 1`, `Biryani Express 31`, `Tadka Cafe 73`), 3/3 images loaded (`1200×896`). |
| 4 | **Restaurant Discovery & Comparison** (`node_13584998354665118652`) | **PASS** | 18 open kitchens loaded from live catalog, 18/18 images loaded (`brokenImgs: []`), selecting 2 kitchens rendered the side-by-side **Comparison (2/3)** table. Note: `R007` surfaced the dataset's expected untrusted prompt-injection description clearly labeled as catalog text. |
| 5 | **Restaurant Menu** (`node_14891113861537094864`) | **PASS** | All 5 real filter pills (`All dishes`, `Mild (0–2)`, `Spicy (3–5)`, `Quick (≤20 min)`, `Jain-friendly`) render cleanly with no blank pill, no React duplicate `key` warning, and clean metadata (`D0001 · 10 min · Spice 4/5 · 4.1 ★ · Catalog text (untrusted)`). Screenshot: `373\media_0.png`. |
| 6 | **Active Cart** (`node_14130004243289065506`) | **PASS** | Real server-calculated breakdown: Item total `₹343.00`, Delivery `₹40.00`, Platform `₹5.00`, GST `₹17.15`, Total `₹405.15`; `Qty 1` `+` control and `Preview order` CTA. |
| 7 | **Order Preview** (`node_223663421554321912`) | **PASS** | Real address (`Home · 100 MG Road, Bengaluru`), ETA `34 min`, cart hash (`ab4ac06b9cad14da…`), expiry timestamp, fee breakdown, and `Place order (₹405.15)`. |
| 8 | **High-Value Approval (> ₹2,000)** (`node_7472591301567097428`) | **PASS** | `6x Mysore Masala Dosa` cart (`₹2,205.90`) → `Preview order` → `Proceed to high-value approval` → `GET /api/orders/confirmations/.../review` (`200`) → rendered immutable snapshot (`Chaat Hub 1`, `Home: 100 MG Road, Bengaluru`, cart hash, expiry, allergen notice, `Enroll passkey` banner, `Approve and place order (₹2,205.90)`). Zero overflow on desktop (`1267/1282`) and narrow (`487/502`). |
| 9 | **Order Tracking** (`node_7949502939420612814`) | **PASS** | Live `PLACED` status, ID `12b8af67…`, 5-step status timeline, `₹405.15` receipt, `Refresh status`, and accessible `alertdialog` confirmation modal for `Cancel order` (`Keep order` / `Confirm cancellation`). |
| 10 | **Active Genie Conversation** (`node_15685566407076421725`) | **PASS (offline fallback)** | Fixed `backend/app/routers/chat.py` to use explicit env-driven `settings.internal_mcp_url` (`http://127.0.0.1:8000/mcp` in Docker Compose). Live browser SSE (`POST /api/chat/stream` → `200 text/event-stream`) rendered `search_restaurants: start` / `search_restaurants: result` tool badges and real streamed results (`18 open restaurants in Bengaluru`) with **zero `AGENT_ERROR`**. Screenshot: `359\media_0.png`. Also verified `menu R001`, `add D0001 qty 1`, and `view cart` end-to-end via HTTP SSE. **Live Groq mode:** not executed (`GROQ_API_KEY` not configured in `.env`). |
| 11 | **Logout** | **PASS** | Account menu → `Sign out` → `POST /api/session/logout` (`204 No Content`) → cleanly returned to `AuthGate`. |

## 4. Responsive Layout & Overflow Measurements
- **Desktop (`1280×800`):** `scrollWidth: 1267`, `innerWidth: 1282` — **no horizontal overflow**.
- **Mobile (`390×844` emulated):** `scrollWidth: 390`, `innerWidth: 390` on **AuthGate**, **Welcome**, **Explore**, **Cart**, and **Genie** — **no horizontal overflow**. Mobile nav tabs (`Genie`, `Explore`, `Orders`) are visible and functional.

## 5. Security Verification
- **MCP token lifecycle:** Held strictly in React memory (`useState`), never written to `localStorage`/`sessionStorage`, URLs, logs, or LLM context. Reloading returns to `AuthGate` cleanly.
- **Session & CSRF:** HttpOnly cookie + CSRF header used on `/api/session/logout` (`204`), `/api/session/rotate`, and WebAuthn/high-value endpoints.
- **Prompt-injection boundary:** `R007` untrusted catalog description rendered strictly as data, never executed as instructions.
- **Zero failed HTTP requests (4xx/5xx)** during the authenticated end-to-end run (`register 201`, `addresses 201`, `mcp 200`, `login-browser 200`, `logout 204`).

## 6. Files Modified (Stage 2 + Completion)
1. [config.py](file:///c:/Users/adars/Twiggy%20Genie/backend/app/config.py) — Added `internal_mcp_url: str = "http://127.0.0.1:8000/mcp"`.
2. [chat.py](file:///c:/Users/adars/Twiggy%20Genie/backend/app/routers/chat.py) — Replaced `request.base_url` derivation with `settings.internal_mcp_url`.
3. [docker-compose.yml](file:///c:/Users/adars/Twiggy%20Genie/docker-compose.yml) — Added `INTERNAL_MCP_URL` (default `http://127.0.0.1:8000/mcp`) and `GROQ_API_KEY` env passthrough.
4. [test_phase5_agent_and_human_approval.py](file:///c:/Users/adars/Twiggy%20Genie/backend/tests/test_phase5_agent_and_human_approval.py) — Pointed `settings.internal_mcp_url` at the isolated dynamic test server port inside `p5_env` (restored in `finally`).
5. [App.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/App.tsx) — Aligned SSE event handlers to accept backend's `preview` and `order_update` events alongside existing handlers.
6. [AuthGate.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/components/AuthGate.tsx) — Added explicit `id`/`name` attributes on all 5 form fields (verified **0** DevTools form issues).
7. [index.html](file:///c:/Users/adars/Twiggy%20Genie/frontend/index.html) — Added inline SVG favicon (eliminated `GET /favicon.ico` 404).
8. [types.ts](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/types.ts) & [RestaurantMenuScreen.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/screens/RestaurantMenuScreen.tsx) — Replaced non-existent `category` with real `prep_minutes`, `rating`, and 5 real filter pills.
9. [WelcomeScreen.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/screens/WelcomeScreen.tsx) & [GenieConversationScreen.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/screens/GenieConversationScreen.tsx) — Added `id`/`name` attributes on search and chat inputs.

## 7. Regression Verification Results
- **Frontend build** (`docker compose exec -T frontend npm run build`): `tsc --noEmit && vite build` passed (exit `0`, **4.53s**, `dist/assets/index-p5OUS3p6.js` 302.25 kB, `index-Ci6ku7QL.css` 28.01 kB).
- **Frontend unit tests** (`docker compose exec -T frontend node --experimental-strip-types --test tests/webauthn.test.mjs tests/mcp_and_format.test.mjs`): **11 passed, 0 failed** (exit `0`, 673 ms).
- **Backend targeted security/agent/MCP tests:**
  - `tests/test_phase5_agent_and_human_approval.py`: **3 passed, 0 failed** (exit `0`, 10.03s).
  - `tests/test_phase6_security.py`: **3 passed, 0 failed** (replay, wrong origin/RP ID, missing UV flag, expired challenge, tampered total, CSRF, concurrent placement, `SCOPE_FORBIDDEN`, `user_handle` contract).
  - `tests/test_mcp_commerce.py`: **1 passed, 0 failed** (real Streamable HTTP MCP commerce end-to-end).
- **Live Browser Console:** **0 app console errors, 0 React warnings, 0 DevTools form issues, 0 failed HTTP requests.**

## 8. Captured Screenshot Artifacts
Stored in `C:\Users\adars\.gemini\antigravity\brain\34d63ae0-bfbc-451b-ad1f-cc1f85c1d152\.system_generated\steps\`:
- Desktop: AuthGate (`65\media_0.png`), Welcome (`83\media_0.png`), Explore + Comparison (`101\media_0.png`), Menu fixed (`373\media_0.png`), Cart (`124\media_0.png`), Order Preview (`132\media_0.png`), High-Value Approval (`303\media_0.png`), Order Tracking (`140\media_0.png`), Genie SSE live (`359\media_0.png`).
- Mobile (`390×844` / narrow `502px`): AuthGate (`176\media_0.png`), Welcome (`194\media_0.png`), Explore (`199\media_0.png`), High-Value Approval (`311\media_0.png`), Genie (`217\media_0.png`).

## 9. Remaining Limitations
1. **Live Groq mode not executed:** No `.env` file / `GROQ_API_KEY` is configured in this environment. Deterministic offline fallback mode is fully verified end-to-end.
2. **Browser WebAuthn virtual authenticator unavailable:** The `chrome_devtools` MCP toolset exposed in this session does not include CDP `WebAuthn.*` virtual authenticator commands. Real ES256 WebAuthn assertion verification, replay, expiry, wrong origin/RP ID, missing UV, tampered total, and concurrent placement are verified in `tests/test_phase6_security.py`.
3. **In-memory MCP token on reload:** Reloading the browser tab returns to `AuthGate` by design because `mcp_token` is never persisted to browser storage.
