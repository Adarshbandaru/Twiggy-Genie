# Stage 1 — Security Hardening & Lockfile Report (`S1–S4`)

**Status:** Complete & verified locally (zero cloud provisioning, zero commits, zero pushes).

## 1. Exact Files Changed / Created
- [main.py](file:///c:/Users/adars/Twiggy%20Genie/backend/app/main.py) — Added pure-ASGI `_SecurityHeadersMiddleware` (outermost, streaming-safe, covers 2xx/4xx/5xx/SSE/`/mcp`), disabled `/docs`, `/redoc`, and `/openapi.json` when `app_env == "production"`, added `/docs`, `/redoc`, `/openapi.json`, and `/docs/*` to `_is_reserved_non_spa_path()` (caught real bug where disabled docs fell back to SPA `index.html`!), and added optional `app_env` kwarg on `create_app()`.
- [config.py](file:///c:/Users/adars/Twiggy%20Genie/backend/app/config.py) — Updated `validate_production_config()` to require `https://` scheme on all `BROWSER_ALLOWED_ORIGINS` and `WEBAUTHN_ALLOWED_ORIGINS` entries when `APP_ENV=production`.
- [auth.py](file:///c:/Users/adars/Twiggy%20Genie/backend/app/routers/auth.py) — Added rate limit on `POST /api/eval/token` (`60/min` keyed strictly by `request.client.host`; ignores spoofable `X-Forwarded-For`).
- [chat.py](file:///c:/Users/adars/Twiggy%20Genie/backend/app/routers/chat.py) — Added rate limit on `POST /api/chat/stream` (`30/min` keyed by `auth.user_id`, once per HTTP request — never per SSE event).
- [mcp_server.py](file:///c:/Users/adars/Twiggy%20Genie/backend/app/mcp_server.py) — Added per-user rate limit on `/mcp` **after** bearer authentication (`120/min` keyed by `auth_ctx.user_id`, returns protocol-compatible `429 RATE_LIMITED` JSON).
- [Dockerfile](file:///c:/Users/adars/Twiggy%20Genie/Dockerfile) — Updated Stage 1 frontend build to copy `frontend/package-lock.json` and run `npm ci --no-audit --no-fund`.
- `frontend/package-lock.json` (new) — Generated without changing any package versions (`npm install --package-lock-only --no-audit --no-fund`).
- [test_stage1_security_hardening.py](file:///c:/Users/adars/Twiggy%20Genie/backend/tests/test_stage1_security_hardening.py) (new) — Focused regression suite for S1 headers/CSP/HSTS, S2 rate limits/spoofed XFF/auth-before-limit/concurrency/SSE-per-request, and S3 HTTPS origin enforcement + prod docs disable.

## 2. Before / After Security Behavior
| Control | Before | After |
|---------|--------|-------|
| **Security headers (`S1`)** | None emitted | Pure-ASGI middleware emits `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, CSP (`script-src 'self'`, Google Fonts, `img-src 'self' data:`, `connect-src 'self'`, `frame-ancestors 'none'`, `base-uri 'self'`, `form-action 'self'`), and `Strict-Transport-Security: max-age=31536000` (prod only; **no** `includeSubDomains`). Applied uniformly to `200`, `401`, `404`, SSE, and `/mcp`. |
| **Rate limits (`S2`)** | Absent on `/api/eval/token`, `/api/chat/stream`, `/mcp` | Enforced via existing in-process limiter: `eval/token` `60/min` per peer IP (ignores spoofed `X-Forwarded-For`), `chat/stream` `30/min` per authenticated user (per HTTP request), `/mcp` `120/min` per authenticated user (after bearer auth; `401` does not consume budget). |
| **Prod HTTPS origins & OpenAPI docs (`S3`)** | Allowed `http://` origins; `/docs`, `/redoc`, `/openapi.json` stayed `200` | `validate_production_config()` rejects non-`https://` origins in production. `/docs`, `/redoc`, and `/openapi.json` return **`404 JSON`** in production and **`200`** in development. |
| **Frontend lockfile (`S4`)** | Missing `package-lock.json` (`npm audit` failed `ENOLOCK`) | Reproducible `frontend/package-lock.json` committed; Docker uses `npm ci`. |

## 3. Test Commands & Actual Results
| Command | Exit | Result |
|---------|------|--------|
| `docker compose exec -T frontend npm audit --omit=dev` | `0` | **`found 0 vulnerabilities`** |
| `docker compose exec -T frontend npm audit` | `0` | **`found 0 vulnerabilities`** |
| `docker compose exec -T frontend npm run build` | `0` | `tsc --noEmit && vite build` passed (3.56s, `index-p5OUS3p6.js` `302.25 kB`) |
| `docker compose exec -T frontend node --experimental-strip-types --test tests/webauthn.test.mjs tests/mcp_and_format.test.mjs` | `0` | **11 passed, 0 failed, 0 skipped** (471 ms) |
| Full backend `pytest -v` (before docs-reservation fix) | `1` | 59 passed, 2 failed in new `test_stage1_security_hardening.py` (caught real `/docs`→SPA fallback bug + missing `with TestClient` lifespan) |
| `docker compose exec -T backend pytest -v tests/test_stage1_security_hardening.py` (after fix) | `0` | **3 passed, 0 failed** (14.82s) → **61/61 unique backend tests passing** |
| `docker build -t twiggy-genie-prod:local .` | `0` | **`374 MB`**, `npm ci` added 82 packages cleanly |
| Isolated prod container check (`PORT=8098`, `APP_ENV=production`, `COOKIE_SECURE=true`) | `0` | `DOCS=404`, `REDOC=404`, `OPENAPI=404`, `SSE_PROD_OK csp=True hsts=max-age=31536000 nosniff=nosniff`, `CLEANUP_OK` |

## 4. `npm audit` Findings
- Production dependencies (`--omit=dev`): **0 vulnerabilities**.
- Full tree including `devDependencies`: **0 vulnerabilities**.
- No packages upgraded, added, or removed.

## 5. Known Limitations & Unresolved Risks
1. **In-process rate limiter:** `backend/app/rate_limit.py` stores sliding-window buckets in process memory; limits reset on restart/sleep and are not shared across multiple replicas.
2. **Direct peer IP keying:** `POST /api/eval/token` ignores `X-Forwarded-For` to prevent spoofing; behind a single reverse proxy (Railway/Render), all users share the proxy's peer IP unless explicit trusted-proxy config is enabled at the ASGI server level (`--proxy-headers --forwarded-allow-ips`).
3. **CSP browser check:** CSP directives were verified on live HTTP headers and against the built bundle (`dist/index.html` + Google Fonts + `data:` SVG favicon); interactive live browser CSP console audit should be re-run in Stage 5 visual QA (not re-opened in Chrome during Stage 1).
4. **Protected controls preserved:** Exact 8 MCP tools, `data/source/`, Alembic migrations `0001`–`0008`, PBKDF2 auth, `HttpOnly`/`SameSite=Strict`/`Secure` cookies, CSRF, ES256 WebAuthn, confirmation/idempotency, allergen caveats, and budget checks remain untouched.

## 6. Final Verification Gate Results — **Verdict: `PASS`**

All required checks executed cleanly against the final unedited working tree (zero test skips, zero xfails, zero weakened controls).

### Exact Final Suite Commands & Results
| Check | Exact Command | Exit Code | Result |
|-------|---------------|-----------|--------|
| **Complete Backend Suite** | `docker compose exec -T backend pytest -v` | **`0`** | **`61 passed, 0 failed, 0 skipped, 61 warnings`** (106.35s) |
| **Frontend Type-Check & Build** | `docker compose exec -T frontend npm run build` | **`0`** | `tsc --noEmit && vite build` passed (4.30s; `index-p5OUS3p6.js` `302.25 kB`, `index-Ci6ku7QL.css` `28.01 kB`) |
| **Frontend Unit Tests** | `docker compose exec -T frontend node --experimental-strip-types --test tests/webauthn.test.mjs tests/mcp_and_format.test.mjs` | **`0`** | **`11 passed, 0 failed, 0 skipped`** (325 ms) |
| **npm audit (prod)** | `docker compose exec -T frontend npm audit --omit=dev` | **`0`** | **`found 0 vulnerabilities`** |
| **npm audit (full)** | `docker compose exec -T frontend npm audit` | **`0`** | **`found 0 vulnerabilities`** |
| **Prod Docker Rebuild (`npm ci`)** | `docker build -t twiggy-genie-prod:local .` | **`0`** | Succeeded cleanly using `frontend/package-lock.json` |
| **MCP Tools Contract Check** | `create_mcp_server()._tool_manager.list_tools()` | **`0`** | Exact 8 tools unchanged: `add_to_cart`, `cancel_order`, `get_menu`, `place_order`, `preview_order`, `search_restaurants`, `track_order`, `view_cart` |

### Isolated Production & Development Container Verification
- **Production (`PORT=8097`, `APP_ENV=production`, `COOKIE_SECURE=true`, temp Postgres):**
  - `HEALTH=200`, `ROOT=200`, `SPA_EXPLORE=200`, `DOCS=404`, `REDOC=404`, `OPENAPI=404`, `MCP_NO_AUTH=401`, `MCP_EVIL=404`.
  - Security headers verified on both `200 /` and `401 /mcp`: `nosniff`, `DENY`, `strict-origin-when-cross-origin`, `camera=(), microphone=(), geolocation=()`, CSP (`script-src 'self'`), and `strict-transport-security: max-age=31536000` (without `includeSubDomains`).
- **Development (`PORT=8096`, `APP_ENV=development`):**
  - `DEV_HSTS_PRESENT=False`, `DEV_DOCS=200`.
- **Cleanup:** Temporary containers (`twiggy-gate-app`, `twiggy-gate-dev`, `twiggy-gate-pg`) and network (`twiggy-gate-net`) removed (`CLEANUP_OK`).

### Final Git State
- **Modified tracked (7):** `.env.example`, `backend/app/config.py`, `backend/app/main.py`, `backend/app/mcp_server.py`, `backend/app/routers/auth.py`, `backend/app/routers/chat.py`, `backend/app/seed.py` (`309 insertions(+), 14 deletions(-)`).
- **Untracked (11):** `.dockerignore`, `Dockerfile`, `backend/app/startup.py`, `backend/start.sh`, `backend/tests/test_deployment_routing.py`, `backend/tests/test_stage1_security_hardening.py`, `docs/PHASE_7_DEPLOYMENT_ASSESSMENT.md`, `docs/SECURITY_AUDIT_7.3.2.md`, `docs/STAGE_0_MASTER_AUDIT.md`, `docs/STAGE_1_SECURITY_HARDENING_REPORT.md`, `frontend/package-lock.json`.
- No database migrations, dataset files, secrets, or MCP tool contracts altered.

### Gate Verdict: **`PASS`**
All Stage 1 acceptance criteria are satisfied. Known limitations (in-process single-replica rate limiter, direct peer-IP keying behind reverse proxies, and deferred Stage 5 browser CSP console audit) remain accurately documented. **Ready for explicit Stage 2 approval.**
