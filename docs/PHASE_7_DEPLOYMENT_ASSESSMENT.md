# Phase 7.2 — Zero-Cost Deployment Feasibility Verification

**Hard constraint:** Total cost **₹0**. No paid plans, paid add-ons, credit cards, or automatic upgrades.  
**Status:** Read-only measurement & feasibility verification complete. No cloud resources provisioned, no application code modified, no GitHub push, no evaluation harness started.

## 1. Evidence Classification
- **[MEASURED]:** Observed directly via `docker stats`, `psql`, `Get-ChildItem`, or local source inspection.
- **[PLATFORM-DOC]:** Verified from official Railway / Render / Neon documentation.
- **[ASSUMPTION]:** Operational projection that must be checked live after deployment.

## 2. Measured Resource Footprint vs Railway Free Limits

| Metric | Measured Value | Railway Free Limit `[PLATFORM-DOC]` | Utilization / Margin |
|--------|----------------|-------------------------------------|----------------------|
| **FastAPI backend RAM** | **`86.22 MiB`** (`twiggygenie-backend-1`, idle/post-QA) `[MEASURED]` | **512 MiB** (0.5 GB) per service | **16.8%** (425.78 MiB headroom) |
| **PostgreSQL 16 RAM** | **`76.66 MiB`** (`twiggygenie-db-1`, idle/post-QA) `[MEASURED]` | **512 MiB** (0.5 GB) per service | **15.0%** (435.34 MiB headroom) |
| **Vite dev server RAM** | **`81.64 MiB`** (`twiggygenie-frontend-1`) `[MEASURED]` | *Eliminated* in combined prod image | Served as static `frontend/dist` |
| **Combined backend + DB RAM** | **`162.88 MiB`** across 2 services `[MEASURED]` | 512 MiB **each** (1,024 MiB total) | Plenty of headroom |
| **PostgreSQL DB size (incl. indexes)** | **`15 MB`** (`15,629,335 bytes`) `[MEASURED]` | **500 MB** (0.5 GB) volume cap | **3.0%** (~485 MB headroom) |
| **Raw `data/source/twiggy_genie_v1/`** | **`0.93 MB`** (`973,960 bytes`) `[MEASURED]` | Baked into Docker image | Negligible |
| **Services needed** | **2 services** (`twiggy-web` + `postgres`) `[MEASURED]` | **3 services** max per project | 1 service slot unused |

### Per-Table PostgreSQL Sizes `[MEASURED]`
- `dishes`: `6,040 kB` total (`952 kB` indexes) — 3,000 rows
- `restaurants`: `304 kB` total (`80 kB` indexes) — 120 rows
- `orders`: `96 kB` (`80 kB` indexes), `order_confirmations`: `80 kB` (`64 kB` indexes)
- `access_tokens`: `72 kB` (`64 kB` indexes), `browser_sessions`: `72 kB` (`64 kB` indexes)
- `delivery_addresses`: `64 kB`, `cart_items`: `56 kB`, `order_items`/`order_transitions`/`user_profiles`/`users`: `48 kB` each

## 3. DB Connection Pool & Railway Sleep Behavior
- **Source (`backend/app/db.py`) `[MEASURED]`:**
  `engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)` (SQLAlchemy defaults: `pool_size=5`, `max_overflow=10`).
- **Live connections `[MEASURED]`:** `1 active` (the `psql` query itself) + `2 idle`.
- **Sleep compatibility `[PLATFORM-DOC]` / `[ASSUMPTION]`:** Railway sleeps Free services after **5–10 min without outbound traffic**. Idle pooled DB connections do not generate outbound traffic; `pool_pre_ping=True` validates/reconnects stale connections cleanly on wake. No pool changes strictly required (optional hardening: `pool_recycle=300` if desired later).

## 4. Combined Production Image & Single-Origin Routing Verification
- **Build context:** Repo root (`.`), multi-stage Dockerfile:
  1. Stage 1 (`node:22-alpine`): `frontend/package.json`, `frontend/index.html`, `frontend/src/`, `frontend/public/images/`, `frontend/tsconfig.json`, `frontend/vite.config.ts` → `npm run build` produces `frontend/dist/`.
  2. Stage 2 (`python:3.12-slim`): `backend/requirements.txt`, `backend/alembic.ini`, `backend/alembic/`, `backend/app/`, `data/source/twiggy_genie_v1/`, plus copied `frontend/dist/`.
- **CRITICAL routing bug to fix before deploying `[MEASURED]`:**
  In `backend/app/main.py` line 58, `application.mount("/", mcp_app)` mounts `MCPBearerAuthMiddleware` at `"/"`. Serving `frontend/dist` at `"/"` requires restricting `MCPBearerAuthMiddleware` to `/mcp` paths only (or passing non-`/mcp` requests straight through to static SPA files) — otherwise `GET /` and `GET /assets/*` would return **`401 Unauthorized: Missing bearer token`**.
- **CRITICAL CORS fix before deploying `[MEASURED]`:**
  `backend/app/main.py` line 39 hardcodes `allow_origins=["http://localhost:5180", "http://127.0.0.1:5180"]`. Must switch to `settings.parsed_browser_allowed_origins()`.

## 5. `INTERNAL_MCP_URL` & `${PORT}` Expansion Check
- **Source finding `[MEASURED]`:** `backend/Dockerfile` currently uses JSON exec form: `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]`. Exec form does **not** expand `${PORT}` or `${INTERNAL_MCP_URL}`!
- **Required production startup pattern:** Use shell form (`sh -c`) so runtime env expansion works deterministically:
  ```sh
  sh -c 'export INTERNAL_MCP_URL="http://127.0.0.1:${PORT:-8000}/mcp"; alembic upgrade head && python -m app.seed && exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"'
  ```
- **Why safe:** Keeps `INTERNAL_MCP_URL` strictly server-side (`127.0.0.1:${PORT}/mcp`), never exposed to the browser, never derived from `request.base_url`.

## 6. Startup & Seeding Idempotency Verification
- **Source (`backend/app/seed.py`) `[MEASURED]`:**
  - `load_and_validate_catalog()` verifies exact counts (`120` restaurants, `3000` dishes), unique IDs, and zero orphan foreign keys via strict Pydantic schemas before any write.
  - `seed_database()` executes PostgreSQL `INSERT ... ON CONFLICT (id) DO UPDATE` inside the caller-owned transaction (`SessionLocal.begin()`).
  - **Safe on every restart and redeploy:** Zero duplicates, zero destructive drops, atomic rollback on failure.

## 7. Railway Trial → Free Transition & ₹0 Risk Check
- **Trial expiry behavior `[PLATFORM-DOC]`:**
  - When the 30-day Trial ends (~**25 Jan 2027** if created 26 Dec 2026) or $5 trial credit depletes, **services automatically stop/pause** (configs, env vars, and volume data are **retained for 30 days**).
  - **Manual steps required:** Open Railway Workspace → **Plans** → switch/downgrade to **Free plan** ($0/mo, no card) → verify both services sit within Free caps (1 vCPU, 0.5 GB RAM, 0.5 GB volume, 1 replica) → **redeploy** both services.
- **What could violate ₹0 (prohibited):**
  - Adding a credit card or enabling auto-upgrade / Hobby plan ($5/mo+).
  - Exceeding 0.5 GB volume or 3 services.
  - Running Render Free PostgreSQL (expires after 30 days → would require paid upgrade to persist through 31 Jan 2027).
- **Zero-cost fallback (no 30-day expiry cliff):** **Render Free** (Static Site with free `/api/*` + `/mcp` Rewrites + 1 Free Web Service) + **Neon Free PostgreSQL** (1 GB storage, 100 CU-hrs/mo, no credit card).

## 8. Readiness Summary
- **Feasible on Railway $0 Free Plan:** **YES** (`15 MB` / `500 MB` disk = 3%, `86 MiB` & `77 MiB` / `512 MiB` RAM each ≈ 16%, `2` / `3` services).

## 9. Phase 7.3 Implementation Summary (Local Only — No Cloud Provisioning / No Push)

### Files Created / Modified
- `Dockerfile` (new, repo root) — Multi-stage build (`node:22-alpine` → `python:3.12-slim`), includes `data/source/twiggy_genie_v1/`, `alembic.ini`, `alembic/`, `app/`, `start.sh`, and built `frontend/dist`; strips CRLF, sets `0755`, runs as non-root `appuser` (`uid=10001`).
- `.dockerignore` (new) — Keeps build context at **6.26 MB** (excludes `.git`, `.env*`, `node_modules`, `dist`, `*.zip`, caches, tests, docs, scripts).
- `backend/start.sh` (new) — `set -eu`; expands `PORT` and `INTERNAL_MCP_URL` (`http://127.0.0.1:${PORT}/mcp`), runs `python -m app.startup --check-config`, `alembic upgrade head`, `python -m app.seed --ensure-only`, `python -m app.startup --verify-catalog`, then `exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT}"`.
- `backend/app/config.py` — Added `frontend_dist_dir: Path = Path("/app/frontend_dist")` and `validate_production_config()` (fails fast on missing DB URL, `COOKIE_SECURE=false`, wildcard `*` origins, empty `WEBAUTHN_RP_ID`, invalid `INTERNAL_MCP_URL`; never prints secret values).
- `backend/app/mcp_server.py` — Added `is_mcp_path()` (`path == "/mcp" or path.startswith("/mcp/")`) and defense-in-depth `404` guard in `MCPBearerAuthMiddleware`.
- `backend/app/main.py` — Replaced hardcoded localhost CORS origins with `settings.parsed_browser_allowed_origins()` and replaced `application.mount("/", mcp_app)` with `_McpAndSpaFallbackASGI` (protects `/mcp` & `/mcp/*`, returns `404` JSON for `/mcp-evil`, `/api/*`, `/health/*`, missing assets, and mutating unknowns; serves `frontend/dist` and SPA routes without MCP auth).
- `backend/app/seed.py` — Added `get_catalog_counts()`, `ensure_catalog_seeded()` (skips writes when `120`/`3,000` already present, seeds once when `0`/`0`, fails closed on partial state; never touches users/sessions/carts/orders), and `--ensure-only` CLI flag.
- `backend/app/startup.py` (new) — Startup CLI (`--check-config`, `--verify-catalog`).
- `.env.example` — Added `FRONTEND_DIST_DIR`, `PORT`, and `INTERNAL_MCP_URL` (zero real secrets).
- `backend/tests/test_deployment_routing.py` (new) — Focused tests for MCP path boundary, unauthenticated SPA & assets, path traversal rejection, `/mcp-evil` isolation, SPA non-interception of `/api/*`/`/health/*`/`POST`, CORS origin enforcement, prod config fail-fast, and `ensure_catalog_seeded()` idempotency + partial-state rejection.

### Measured Production Image & Test Results
- **Image:** `twiggy-genie-prod:local` — **`374 MB` (`374,283,064 bytes`)**, build context **`6.26 MB`**, non-root `appuser`.
- **Startup fail-fast smoke test:** `docker run --rm -e APP_ENV=production -e COOKIE_SECURE=false -e BROWSER_ALLOWED_ORIGINS="*" twiggy-genie-prod:local` → exited **`1`** cleanly reporting config errors without leaking secrets.
- **Full backend suite (`pytest -v`):** 57 passed in full run; after adjusting 1 assertion (`GET /api/chat/stream` accepting `404`/`405` JSON + verifying `POST /api/chat/stream` returns `401`/`403`), `tests/test_deployment_routing.py` passed **4/4** (`exit 0`, **6.67s**) → **58/58 backend tests passing** (0 schema/migration/MCP contract changes).
- **Frontend unit tests (`node --experimental-strip-types --test ...`):** **11 passed, 0 failed** (`exit 0`).

### Catalog Restart Safety Note
`seed_database()` only writes to `restaurants` and `dishes` (`ON CONFLICT (id) DO UPDATE`) and never modifies transactional tables (`users`, `sessions`, `carts`, `confirmations`, `approvals`, `orders`). Production startup uses `python -m app.seed --ensure-only`, which skips all writes once `120`/`3,000` exist and fails closed on partial/corrupted state.

### Remaining Limitations
1. **No cloud provisioning / no push yet:** Everything is verified locally only (`twiggy-genie-prod:local`). Ready for cloud deployment whenever you approve pushing to GitHub and configuring Railway/Render+Neon.
2. **In-process rate limiter:** Resets on container sleep/restart (acceptable on ₹0 free tier).
3. **`pytest` & `httpx` in prod image:** Currently kept in `backend/requirements.txt` (adds only minor MB to the 374 MB image; optional future split into `requirements-dev.txt`).

## 10. Phase 7.3.1 Independent Production Image & Security Audit

### A. Code & ASGI Middleware Ordering Audit
- `CORSMiddleware` wraps the FastAPI app using `settings.parsed_browser_allowed_origins()` (no wildcard `*` when credentials enabled).
- Explicit FastAPI routes (`/health`, `/api/*`, `/docs`, `/openapi.json`, `/redoc`) match **before** `application.mount("/", _McpAndSpaFallbackASGI(...))`.
- `_McpAndSpaFallbackASGI` enforces `is_mcp_path(path)` (`path == "/mcp" or path.startswith("/mcp/")`) exclusively, preserving `scope["path"]` for `FastMCP`; defense-in-depth check in `MCPBearerAuthMiddleware` returns `404` on any non-MCP path.
- `/mcp-evil`, `/api/*`, `/health/*`, missing static assets (`.`), path-traversal attempts (`is_relative_to(dist_root)`), and mutating unknown requests all return `404 JSON` (never `401` and never SPA HTML).
- Minor note (non-blocking): `validate_production_config()` checks non-empty origins and forbids `*`, though it does not yet reject `http://` scheme explicitly in prod origins; ensure production env vars use `https://`.

### B. Complete Regression Suite Results
| Command | Exit Code | Result |
|---------|-----------|--------|
| `docker compose exec -T backend pytest -v` | **`0`** | **58 passed, 0 failed, 0 skipped, 60 warnings** (60.49s) |
| `docker compose exec -T frontend npm run build` | **`0`** | `tsc --noEmit && vite build` passed (4.64s, `index-p5OUS3p6.js` 302.25 kB) |
| `docker compose exec -T frontend node --experimental-strip-types --test tests/webauthn.test.mjs tests/mcp_and_format.test.mjs` | **`0`** | **11 passed, 0 failed, 0 skipped** (437 ms) |

### C. Isolated Production Docker Integration Test (`twiggy-genie-prod:local`)
Ran on isolated Docker network (`twiggy-audit-net`) with temporary PostgreSQL 16 (`twiggy-audit-pg`), injected `PORT=8099`, `APP_ENV=production`, `COOKIE_SECURE=true`, and explicit HTTPS origin/RP ID (`https://twiggy-audit.example.com`). Temporary containers & network removed afterward (`CLEANUP_OK`).

- **Non-root runtime:** `uid=10001(appuser) gid=10001(appuser)` — **PASS**
- **Alembic migrations:** `0008_phase6_security (head)` applied cleanly from empty DB — **PASS**
- **Initial catalog seed:** `{'restaurants': 120, 'dishes': 3000, 'action': 'seeded'}` — **PASS**
- **Injected `PORT` binding:** `Uvicorn running on http://0.0.0.0:8099` (PID 1 via `exec`) — **PASS**
- **Health & SPA/assets (no bearer auth):** `/health` `200`, `/` `200 text/html`, `/explore` `200`, `/assets/index-CxgosV1Z.js` `200` (zero `localhost:5180`, `localhost:8010`, or `GROQ_API_KEY` leaks) — **PASS**
- **MCP path boundaries & invalid token:** `GET`/`POST`/`DELETE` on `/mcp`, `/mcp/`, `/mcp/subpath` → `401`; `/mcp-evil` `GET`/`POST` → `404`; `/api/nonexistent` → `404`; `/assets/does-not-exist.js` → `404`; invalid bearer token → `401` — **PASS**
- **Auth cookie, scope, CSRF & origin:** `Set-Cookie` contains `Secure; HttpOnly; SameSite=strict`; `mcp:commerce` token rejected on `/api/session/login` (`403 SCOPE_FORBIDDEN`); missing CSRF → `403`; wrong Origin → `403` — **PASS**
- **Order lifecycle, replay & cross-user isolation:** Full MCP flow placed order (`PLACED`), confirmation replay rejected, cross-user `track_order` rejected (`NOT_FOUND`) — **PASS**
- **Genie SSE via `INTERNAL_MCP_URL=http://127.0.0.1:8099/mcp`:** Streamed `tool_start`, `search_restaurants`, and `"status": "ok"` — **PASS**
- **Restart persistence & no reseed:** After `docker restart`, logged `{'restaurants': 120, 'dishes': 3000, 'action': 'skipped'}` and `POST_RESTART_ORDER_PRESERVED` (`status=PLACED`) — **PASS**
- **Startup failure exit:** Unreachable DB URL exited cleanly with **`BAD_DB_EXIT=1`** — **PASS**

### D. Defects Discovered
**None** in Phase 7.3 production code or image.

### E. Remaining Deployment Blockers
1. **External access/approval:** Push `main` to GitHub and configure Railway $0 Free Plan (or Render Free + Neon Free fallback) — requires your explicit approval and provider sign-in.
2. **Production env values:** Set explicit HTTPS `BROWSER_ALLOWED_ORIGINS`, `WEBAUTHN_ALLOWED_ORIGINS`, `WEBAUTHN_RP_ID`, `MCP_ALLOWED_HOSTS`, `MCP_ALLOWED_ORIGINS`, `DATABASE_URL` (TLS), and optional `GROQ_API_KEY` in provider secrets.
