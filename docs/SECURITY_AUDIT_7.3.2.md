# Phase 7.3.2 — Comprehensive Security Audit & Hardening Report

**Repository:** `C:\Users\adars\Twiggy Genie` (baseline commit `19f4de8` + Phase 7.3 local deployment files)  
**Stage:** Stage 1 — Audit complete (no application code modified; targeted fixes proposed below)  
**Decision:** **`CONDITIONALLY READY`** *(0 Critical, 0 High; 3 Medium hardening gaps recommended prior to public launch)*

---

## 1. Executive Summary
Twiggy Genie demonstrates strong core security fundamentals: PBKDF2-HMAC-SHA256 password hashing (600,000 iterations), SHA-256-hashed 256-bit opaque bearer/session/CSRF tokens, strict `mcp:commerce` vs interactive browser-session separation, real ES256 WebAuthn step-up verification above ₹2,000, row-locked idempotent commerce transactions, strict `/mcp` path-boundary routing, non-root Docker runtime (`uid=10001`), and zero secrets in working tree or Git history. No Critical or High exploitable vulnerabilities were found. Three Medium hardening items (security response headers, rate limiting on `/api/eval/token` + `/api/chat/stream` + `/mcp`, and HTTPS-scheme enforcement + disabling OpenAPI docs in production) should be addressed before public deployment.

## 2. Scope & Methodology
- Direct inspection of live source code, Dockerfiles, `.dockerignore`, `.gitignore`, `.env.example`, startup script, and Git history (`19f4de8`).
- Static pattern scans for leaked secrets, XSS sinks, browser storage misuse, command injection, unsafe deserialization, raw SQL construction, security headers, and rate-limit coverage.
- Dependency inventory (`pip list --format=freeze` in backend; `npm audit --omit=dev` attempted in frontend).
- Cross-referenced against prior live verification (`58/58` backend pytest, `11/11` frontend unit tests, isolated production container audit on `PORT=8099`).

## 3. Files & Components Inspected
- **Config & Docker:** `Dockerfile`, `.dockerignore`, `.env.example`, `.gitignore`, `docker-compose.yml`, `backend/start.sh`, `backend/app/config.py`, `backend/app/startup.py`, `backend/app/seed.py`.
- **Entrypoint & MCP:** `backend/app/main.py`, `backend/app/mcp_server.py`.
- **Auth, Session, WebAuthn, Rate Limit:** `backend/app/auth.py`, `backend/app/browser_auth.py`, `backend/app/webauthn.py`, `backend/app/rate_limit.py`, `backend/app/routers/auth.py`, `backend/app/routers/session.py`, `backend/app/routers/webauthn.py`, `backend/app/routers/profile.py`, `backend/app/routers/orders.py`, `backend/app/routers/chat.py`.
- **Frontend:** `frontend/src/` static scan across all screens, components, `mcpClient.ts`, `webauthn.ts`, `types.ts`.

## 4. Findings by Severity

### Critical / High
- **None found.**

### Medium
| ID | Finding | Location | Evidence & Risk |
|----|---------|----------|-----------------|
| **M1** | **Missing HTTP security headers** | `backend/app/main.py` | Grep returned `NO_SECURITY_HEADERS`. Responses lack `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Content-Security-Policy`, and `Strict-Transport-Security` (prod). Increases clickjacking, MIME-sniffing, and XSS blast radius. |
| **M2** | **Rate limiting gaps on unauthenticated / costly endpoints** | `backend/app/routers/auth.py`, `backend/app/routers/chat.py`, `backend/app/mcp_server.py` | `check_rate_limit()` covers `register`, `login`, `session_login`, `review_nonce`, `hv_approve`, `wa_reg`, and `wa_appr` — **not** `POST /api/eval/token` (anonymous DB user creation), `POST /api/chat/stream` (LLM cost/abuse), or `/mcp` (query flood). Note: current limiter is in-process (`_buckets`) and resets on sleep/restart. |
| **M3** | **Production origin scheme & OpenAPI docs hardening** | `backend/app/config.py`, `backend/app/main.py` | `validate_production_config()` forbids empty values and `*`, but does not enforce `https://` scheme for `BROWSER_ALLOWED_ORIGINS` / `WEBAUTHN_ALLOWED_ORIGINS`. Default FastAPI `/docs`, `/redoc`, and `/openapi.json` remain enabled in production (`DEFAULT_DOCS_ENABLED`). |

### Low
| ID | Finding | Location | Evidence & Risk |
|----|---------|----------|-----------------|
| **L1** | **Missing `frontend/package-lock.json`** | `frontend/` | `npm audit --omit=dev` exited `1` (`ENOLOCK`). Prevents deterministic lockfile installs and automated npm CVE auditing. |
| **L2** | **Optional `Origin` header on login/register** | `backend/app/routers/session.py` (`_check_login_origin`) | Checks `if origin and origin not in allowed`, allowing requests without an `Origin` header (useful for CLI/test clients; browsers always send `Origin` on cross-site POST and SameSite=Strict blocks cross-site cookies). |
| **L3** | **Duplicate email returns `409 CONFLICT`** | `backend/app/routers/session.py` | Minor account-enumeration signal on registration; standard UX trade-off. |
| **L4** | **Dev/test packages in production image** | `backend/requirements.txt` | `pytest==8.4.2` is installed in the runtime Docker image (no route exposure, minor extra attack surface/size). |

### Informational
- **I1 — External security scanners not installed:** `gitleaks`, `trivy`, `pip-audit`, `safety`, `semgrep`, `bandit`, and OWASP ZAP are absent locally.
- **I2 — WebAuthn `sign_count == 0`:** `backend/app/webauthn.py` checks `if cred.sign_count > 0 and sign_count <= cred.sign_count:`, matching WebAuthn spec for synced passkeys that report constant `0`; single-use challenge consumption prevents replay.
- **I3 — Positive controls verified in source:**
  - **Secrets:** Working tree (`WT_CLEAN`) and Git history (`GIT_HISTORY_GSK_CLEAN`) show 0 matches for `gsk_*`, `sk-*`, `AKIA*`, or PEM private keys; `.env` is absent and gitignored/dockerignored.
  - **XSS / Browser storage:** Zero `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `eval(`, `new Function`, `document.write`, `window.open`, `localStorage`, or `sessionStorage` usages in `frontend/src/` (only a comment in `App.tsx:40`).
  - **Injection / RCE:** Zero `subprocess`, `os.system`, `pickle`, `yaml.load`, `eval`, `exec`, `debug=True`, or string-interpolated SQL in `backend/app/`. Only static `text("SELECT 1")` and `text("is_default IS TRUE")`.
  - **Auth / Crypto / Isolation:** PBKDF2-HMAC-SHA256 (`600,000` iters), SHA-256 hashed tokens, `hmac.compare_digest` CSRF verification, `HttpOnly` + `SameSite=Strict` + env-driven `Secure` cookie, strict `mcp:commerce` scope rejection on `/api/session/login`, strict `/mcp` path boundary (`is_mcp_path`), non-root container (`uid=10001`).

## 5. Proposed Targeted Fixes (Awaiting Approval — Stage 2)
1. **M1 — Security headers middleware (`backend/app/main.py`):** Add a minimal ASGI/HTTP middleware setting `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, a tight CSP compatible with Google Fonts (`fonts.googleapis.com`, `fonts.gstatic.com`) & `data:` inline SVG favicon, and `Strict-Transport-Security` when `APP_ENV=production`.
2. **M2 — Targeted rate limits (`auth.py`, `chat.py`, `mcp_server.py`):** Reuse existing `check_rate_limit()` on `POST /api/eval/token` (per-IP), `POST /api/chat/stream` (per-user), and `/mcp` (per-token/user, generous limit so normal tool bursts never fail). No paid Redis added; document in-process restart limitation.
3. **M3 — Prod HTTPS check & docs toggle (`config.py`, `main.py`):** Require `https://` prefix on `BROWSER_ALLOWED_ORIGINS` and `WEBAUTHN_ALLOWED_ORIGINS` when `APP_ENV=production`; disable `/docs`, `/redoc`, and `/openapi.json` when `APP_ENV=production`.
4. **L1 (optional):** Generate and commit `frontend/package-lock.json` and run `npm audit --omit=dev`.

## 6. Verification Evidence Executed
| Check | Command | Exit | Result |
|-------|---------|------|--------|
| Secret & static pattern scan | `python scratch/sec_scan.py` | `0` | `WT_CLEAN`, `GIT_HISTORY_GSK_CLEAN`, `FE_CLEAN`, `BE_STATIC_CLEAN`, `NO_SECURITY_HEADERS`, `DEFAULT_DOCS_ENABLED` |
| Python package inventory | `docker compose exec -T backend pip list --format=freeze` | `0` | 48 packages listed (`cryptography==51.0.1`, `fastapi==0.168.4`, `mcp==1.30.0`, `pydantic==2.14.4`, `SQLAlchemy==2.1.10`, `starlette==1.11.2`, `uvicorn==0.58.0`) |
| Node dependency audit | `docker compose exec -T frontend npm audit --omit=dev --audit-level=moderate` | `1` | `ENOLOCK` — no `package-lock.json` present |
| Prior Phase 7.3.1 regression (unchanged code) | Backend `pytest -v`, Frontend build + unit tests, isolated Docker container audit (`PORT=8099`) | `0` | **58/58** backend, **11/11** frontend, Vite build clean, non-root `uid=10001`, MCP boundary & restart persistence **PASS** |

## 7. Remaining Risks & Limitations
- In-process rate limiter resets on sleep/restart and is not shared across multiple replicas (acceptable on ₹0 single-replica free tier).
- `pip-audit` / `trivy` / `gitleaks` / OWASP ZAP are not installed locally, so CVE-database matching and automated DAST scanning were **not** executed.
- Live Groq LLM responses were **not** tested (`GROQ_API_KEY` not set).
- Live browser WebAuthn biometric assertion was **not** executed (`chrome_devtools` MCP toolset lacks CDP `WebAuthn.*` virtual authenticator); cryptographic verification is covered by `test_phase6_security.py`.

## 8. Explicitly Not Tested in This Audit Pass
- Automated CVE scanning against OSV/NVD (`pip-audit`, `npm audit` due to missing lockfile, `trivy`).
- OWASP ZAP passive/baseline DAST scan.
- Multi-replica distributed rate-limiting behavior.
- Load/DoS stress testing and oversized body flooding beyond Pydantic/FastAPI defaults.
- Cloud provider TLS termination & proxy `X-Forwarded-For` header behavior (pending deployment).

## 9. Verdict
**`CONDITIONALLY READY`** — No Critical or High issues block local readiness. Recommend approving the minimal **M1–M3** hardening pass above (security headers, rate limits on `/api/eval/token` + `/api/chat/stream` + `/mcp`, HTTPS scheme validation + prod OpenAPI disable) before pushing and deploying publicly.
