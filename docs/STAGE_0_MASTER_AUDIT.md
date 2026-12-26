# Twiggy Genie — Stage 0: Master Product, Visual & Security Audit

**Repository:** `C:\Users\adars\Twiggy Genie`  
**Audit Type:** Read-only baseline (zero application code, dependency, schema, migration, or config changes).  
**Only File Created:** `docs/STAGE_0_MASTER_AUDIT.md`

---

## 1. Executive Summary
Twiggy Genie is functionally complete through Phase 6.7 (commerce, auth, WebAuthn, 8 MCP tools, SSE agent), Stage 2 (8 Stitch screens wired to real APIs), and Phase 7.3 (single-origin multi-stage production Docker image, verified at `374 MB` on isolated Postgres). Baseline suites pass cleanly (**58/58** backend pytest, **11/11** frontend unit tests, clean `tsc --noEmit && vite build`). The primary opportunities before public launch fall into three buckets: **(1)** targeted backend security hardening (HTTP security headers, rate limits on `/api/eval/token` + `/api/chat/stream` + `/mcp`, HTTPS scheme check & prod OpenAPI disable), **(2)** brand/theme elevation toward the requested **forest green / warm cream / muted gold** palette with true light/dark theming, restrained high-craft motion, and `prefers-reduced-motion` support, and **(3)** performance hygiene (compressing `4.92 MB` of unoptimized JPEGs, lazy loading, and splitting `App.tsx`).

---

## 2. Actual Project Architecture
- **Frontend (`frontend/src/`, React 19 + Vite 6 + TypeScript 5.7 + Tailwind v4):**
  - Central state & navigation orchestrator: `App.tsx` (24,905 B; manages 8 screens, in-memory `mcpToken` & `csrfToken`, SSE streaming, and WebAuthn ceremony).
  - Clients & crypto: `mcpClient.ts` (2,187 B — stateless Streamable HTTP JSON-RPC client to `/mcp`), `webauthn.ts` (4,414 B — `navigator.credentials.create`/`.get`, Base64URL, SPKI DER → PEM), `types.ts` (4,433 B).
  - Shared UI: `AuthGate.tsx` (12,719 B), `ShellHeader.tsx` (8,374 B), `UiPrimitives.tsx` (2,023 B).
  - Screens (8): `WelcomeScreen.tsx` (8,009 B), `GenieConversationScreen.tsx` (10,070 B), `DiscoveryScreen.tsx` (10,204 B), `RestaurantMenuScreen.tsx` (9,952 B), `ActiveCartScreen.tsx` (8,553 B), `OrderPreviewScreen.tsx` (7,186 B), `HighValueApprovalScreen.tsx` (5,456 B), `OrderTrackingScreen.tsx` (9,966 B).
  - Styling: `index.css` (3,180 B — 32 Tailwind v4 `@theme` tokens from *Twiggy Genie Editorial*: ivory `#FDF9F3`, espresso burgundy `#4F0518`, toasted saffron `#954A02`).
  - Assets: 6 JPEGs in `frontend/public/images/` (`4.92 MB` total).
- **Backend (`backend/app/`, FastAPI + SQLAlchemy 2.1 + PostgreSQL 16 + Alembic 1.20 + MCP SDK 1.30):**
  - Entrypoint & routing: `main.py` (`CORSMiddleware` from `settings.parsed_browser_allowed_origins()`, explicit routers, `_McpAndSpaFallbackASGI` dispatching `/mcp` & `/mcp/*` exclusively to `MCPBearerAuthMiddleware` → `FastMCP`).
  - Commerce & catalog: `commerce.py` (42,381 B), `services.py` (9,742 B), `repositories.py`, `caveats.py` (2,003 B), `seed.py` (`ensure_catalog_seeded()`).
  - AI & MCP: `agent.py` (15,293 B), `llm.py` (Groq adapter + offline fallback), `mcp_server.py` (15,865 B — exact 8 tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).
  - Security: `auth.py` (PBKDF2-HMAC-SHA256 600k iters, SHA-256 hashed 256-bit tokens, `mcp:commerce` vs `user:interactive`), `browser_auth.py` (`HttpOnly`, `SameSite=Strict`, env-driven `Secure`, `Origin` + `X-CSRF-Token`), `webauthn.py` (ES256 P-256, UP+UV flags, RP ID hash, origin allowlist, `sign_count`), `rate_limit.py` (in-process sliding window).
  - Routers (6): `auth.py`, `session.py`, `webauthn.py`, `profile.py`, `orders.py`, `chat.py` (22 REST endpoints total + `/health`).
- **Database:** PostgreSQL 16 Alpine, Alembic head **`0008_phase6_security (head)`** (linear chain `0001`–`0008`), `15 MB` total size (`120` restaurants, `3,000` dishes).
- **Production Container:** Root multi-stage `Dockerfile` (`node:22-alpine` → `python:3.12-slim`), `374 MB`, non-root `appuser` (`uid=10001`), `backend/start.sh` (`set -eu`, runtime `PORT` + `INTERNAL_MCP_URL`, config check, migrations, `--ensure-only` seed, catalog count check, `exec uvicorn`).

---

## 3. Git & Working-Tree Baseline
- **Branch:** `main`
- **HEAD commit:** `19f4de8 chore(twiggy): establish project baseline after stage 2`
- **Tracked modified (Phase 7.3 uncommitted):** `.env.example`, `backend/app/config.py`, `backend/app/main.py`, `backend/app/mcp_server.py`, `backend/app/seed.py`.
- **Untracked (Phase 7.3 / 7.3.2):** `.dockerignore`, `Dockerfile`, `backend/app/startup.py`, `backend/start.sh`, `backend/tests/test_deployment_routing.py`, `docs/PHASE_7_DEPLOYMENT_ASSESSMENT.md`, `docs/SECURITY_AUDIT_7.3.2.md`.
- **Audit impact:** Only `docs/STAGE_0_MASTER_AUDIT.md` will be added; all existing modified/untracked files preserved untouched.

---

## 4. Screen-by-Screen Visual Audit (All 8 Screens)

*Current theme:* *Twiggy Genie Editorial* (ivory `#FDF9F3`, espresso burgundy `#4F0518`, saffron `#954A02`, `Yrsa` + `Lato` + `Red Hat Mono`, 1px `#DAC0C2` hairline borders, pill buttons).

> **Audit Basis Qualifications:**
> - **Stitch references:** Native Stitch PNG screenshots were unavailable (`screenshot: {}` returned by Stitch MCP); comparisons relied on retrieved Stitch markup/design tokens and previous Stage 2 Chrome screenshots.
> - **Responsive overflow checks:** Mobile (`390×844`) and desktop (`1280×800`) overflow measurements were carried forward from Stage 2 browser QA and were **not** repeated during Stage 0.
> - **Accessibility checks:** Findings reflect static source/attribute counts (`aria-`, `role=`, `prefers-reduced-motion`, `loading="lazy"`) only — **not** a full keyboard focus-trap, screen-reader (NVDA/VoiceOver), or WCAG color-contrast audit.

| # | Screen & File | Implemented vs Stitch Reference | Specific Issues / Opportunities | Severity | Stage |
|---|---------------|---------------------------------|----------------------------------|----------|-------|
| 1 | **Welcome & Discovery** (`WelcomeScreen.tsx`) | Hero greeting, search pill, 3 quick prompts, 3-col featured grid, continue-session strip. Real data via `/mcp`. | No image `loading="lazy"` or intrinsic aspect-ratio box; search CTA lacks keyboard shortcut hint; no hero entrance stagger; uses burgundy/ivory instead of target forest/cream/gold. | Low | Stage 2–4 |
| 2 | **Active Genie Conversation** (`GenieConversationScreen.tsx`) | 2-col split, scrollable thread, `Red Hat Mono` MCP tool badges, pinned composer, sticky cart aside. Real SSE stream. | Tool event pills lack expandable detail drawer; no streaming typing indicator motion; no toast stack on cart additions from chat; `scrollIntoView` auto-scroll on new tokens missing. | Low | Stage 3–4 |
| 3 | **Restaurant Discovery & Comparison** (`DiscoveryScreen.tsx`) | Filter chips, side-by-side comparison table (up to 3), 2-col grid. Real catalog. | Static 6 cuisine-mapped images recycled across 18–20 kitchens; comparison table lacks subtle enter/collapse transition; no drag-to-reorder priority in comparison. | Low | Stage 2–4 |
| 4 | **Restaurant Menu** (`RestaurantMenuScreen.tsx`) | Real filters (`All dishes`, `Mild`, `Spicy`, `Quick`, `Jain-friendly`), untrusted metadata markers, allergen notices, sticky `Your selection` aside. | Dishes share recycled cuisine images (`770–939 KB` each); add-to-cart feedback relies on top banner instead of anchored toast/odometer on cart badge; no `loading="lazy"` on dish thumbnails. | Medium | Stage 2, 4 |
| 5 | **Active Cart** (`ActiveCartScreen.tsx`) | Itemized list, additive `Qty +` button (matches MCP contract), fee/GST/total summary, `> ₹2,000` notice. | No rolling odometer on total updates; no decrement UI (correctly matches backend contract — note contract gap rather than faking); `Qty` cap `25` hint is subtle. | Low | Stage 3 |
| 6 | **Order Preview** (`OrderPreviewScreen.tsx`) | Address, ETA, truncated `cart_hash`, expiry time, items, caveat notices, fee breakdown, explicit CTA. | Expiry time is static string (no live countdown tick); no clear visual contrast step distinguishing standard (`Place order`) vs high-value (`Proceed to high-value approval`) path on dark backgrounds until themed. | Low | Stage 2–3 |
| 7 | **High-Value Approval** (`HighValueApprovalScreen.tsx`) | Focused warning panel, immutable snapshot items, address, hash, expiry, allergen notice, `Enroll passkey` banner, real WebAuthn CTA. | Strong trust clarity; needs calm animated checkmark/lock confirmation state **only after** server verification completes; zero flashy motion during security step. | Info | Stage 3 |
| 8 | **Order Tracking** (`OrderTrackingScreen.tsx`) | Live status pill, 5-step vertical timeline, receipt aside, `Cancel order` gated strictly to `PLACED`/`ACCEPTED`, accessible `alertdialog`. | Static checkmarks (good candidate for SVG stroke-draw checkmark on stage completion); no swipe-to-refresh or subtle live pulse dot on active stage; no auto-polling toggle (manual `Refresh status` only). | Low | Stage 3 |

**Cross-screen findings:**
- **0** `prefers-reduced-motion` rules (`frontend/src/index.css`).
- **0** `dark:` theme tokens / dark-mode support (`index.css`, `index.html`).
- **37** `aria-`/`role=` attributes present (good foundation), **69** basic utility transition/hover/focus declarations.
- **No horizontal overflow** observed on `390×844` mobile and `1280×800` desktop in prior live Chrome verification.

---

## 5. Brand & Design-System Assessment (Target: Forest Green, Warm Cream & Muted Gold)
**Current palette vs target direction:**
- Current (`index.css`): Ivory `#FDF9F3`, **Burgundy `#4F0518`**, **Saffron `#954A02`**, Hairline `#DAC0C2`.
- Target: **Forest green** (primary authority — e.g. `#163A2B` / `#1F4D3A`), **Warm cream** (light canvas — `#FAF6EE` / `#F2ECE0`), **Muted gold** (restrained accents, ratings, high-value highlights — `#B08D57` / `#C5A267`), plus cohesive **Deep forest/charcoal dark mode** (`#0F1915` surface, `#172520` elevated, `#F5F1E8` ink, `#C8A86E` muted gold).
- **Required design-system work (future Stage 2):** Convert `@theme` colors into semantic CSS custom properties (`--bg-canvas`, `--bg-card`, `--ink-primary`, `--accent-primary`, `--accent-gold`, `--border-subtle`) toggled via `[data-theme="dark"]` (preserving `Yrsa` + `Lato` + `Red Hat Mono` typography, 1px hairline depth, 8px card radii, pill CTAs, and **zero** generic blue-purple gradients or glassmorphism).

---

## 6. Motion Inventory (10 Requested Interactions)

| # | Interaction | Exists? | Useful Here? | Owner Component | Complexity | Perf / A11y Risk & Freq Guidance |
|---|-------------|---------|--------------|-----------------|------------|----------------------------------|
| 1 | Ink-spreading dark-mode transition | No | **Yes** (occasional toggle) | `ShellHeader.tsx` + root theme controller | Medium | Use View Transitions API (`clip-path: circle(...)`) with instant fallback under `prefers-reduced-motion`. |
| 2 | Rolling number odometer | No | **Yes** (cart total & badge count) | `UiPrimitives.tsx` (`OdometerPrice`) | Low–Med | CSS `transform: translateY` on digits only; `aria-live="polite"` with static formatted text for screen readers. |
| 3 | Text scramble/decode headline | No | **Limited** (Welcome hero only, once per mount) | `WelcomeScreen.tsx` | Low | **Skip** on menus/checkout/approval (hurts readability & trust). Disable under reduced motion. |
| 4 | Drag lift w/ shadow + list response | No | **Optional** (Comparison reorder only) | `DiscoveryScreen.tsx` | High | Omit from frequent cart/menu actions; high complexity vs value. |
| 5 | Avatar stack fan-out | No | **Not applicable** | — | Low | Single-user ordering app has no multi-user collaborator stack; **omit** (don't invent fake avatars). |
| 6 | Collapsing/expanding toast stack | No | **Yes** (replaces single top banner) | `UiPrimitives.tsx` (`ToastStack`) | Medium | Transform/opacity only; auto-dismiss non-errors; keep errors sticky & `role="alert"`. |
| 7 | Swipe-to-reveal row actions | No | **Not useful yet** | `ActiveCartScreen.tsx` | Medium | Backend MCP cart contract has no remove/decrement tool; **omit** until/unless a real backend endpoint exists. |
| 8 | Animated checkmark drawing | No | **Yes** (Order Tracking stages & post-server approval) | `OrderTrackingScreen.tsx`, `HighValueApprovalScreen.tsx` | Low | Crisp SVG `stroke-dashoffset` draw (240ms). Only play **after** server confirms state. |
| 9 | Depth carousel (sharp active + receding sides) | No | **Optional** (Welcome featured 3 kitchens) | `WelcomeScreen.tsx` | Medium | Keep accessible arrow/keyboard controls; degrade to static grid on mobile or reduced motion. |
| 10 | Collapsing list/accordion transition | No | **Yes** (MCP tool call payloads, allergen caveats, fee details) | `GenieConversationScreen.tsx`, `UiPrimitives.tsx` | Low | CSS `grid-template-rows: 0fr -> 1fr` (no layout-thrashing `height: auto` JS). |

**Motion principles summary:** Currently missing `prefers-reduced-motion` globally, interruptible transitions, origin-based enter, and restrained stagger. Keep frequently repeated controls (filter chips, `+` add to cart, menu browsing) crisp (`100–140ms ease-out`, zero bounce/exaggeration). Reserve anticipation/follow-through strictly for infrequent milestones (order placed, theme switch, toast enter).

---

## 7. Frontend Engineering Findings
- **`App.tsx` coupling (Medium):** 24.9 kB file holds auth state, MCP fetches, SSE stream parsing, WebAuthn orchestration, and screen routing. Splitting into focused hooks (`useAuthSession`, `useCart`, `useGenieStream`) improves maintainability and reduces re-renders during SSE token streaming.
- **No `frontend/package-lock.json` (Low/Medium):** Non-deterministic `npm install` and breaks `npm audit` (`ENOLOCK`).
- **No frontend component/interaction tests (Medium):** Existing 11 Node unit tests cover helpers (`webauthn.ts`, `mcpClient.ts`, `types.ts`) only — no DOM/render tests for the 8 screens.
- **Missing client-side state hydration note (Info):** Reloading returns to `AuthGate` by design (in-memory `mcp_token`); good security trade-off, should be clearly explained in UX copy.

---

## 8. Backend Architecture Findings
- **Strengths:** Clean separation between `routers/`, `services.py`, `repositories.py`, `commerce.py`, `mcp_server.py`, `webauthn.py`, `auth.py`, `browser_auth.py`. Exact 8 MCP tools intact; strict `Decimal` pricing; row-locked `SELECT ... FOR UPDATE` on default address, confirmation consumption, and WebAuthn challenges.
- **Coupling / maintainability:** `commerce.py` is 42.4 kB (handles cart, preview, snapshot integrity, high-value review, order placement, lifecycle, cancellation); readable today, monitor growth before splitting.
- **Minor dead/redundant check:** `backend/app/main.py` returns `404 JSON` on `GET /api/chat/stream` (safe, prevents SPA leakage) rather than `405`.
- **In-process rate limiter:** `rate_limit.py` resets on restart/sleep and is single-replica only.
- **Production image size optimization (Low):** `pytest` is installed via `backend/requirements.txt` inside the runtime image.

---

## 9. Security Findings Summary (Verified Against Current Source)
*(Full details also in `docs/SECURITY_AUDIT_7.3.2.md`.)*

| ID | Severity | Finding | File / Endpoint | Recommended Fix | Stage |
|----|----------|---------|-----------------|-----------------|-------|
| **S1** | **Medium** | Missing HTTP security headers (`CSP`, `HSTS`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`). | `backend/app/main.py` | Add minimal ASGI/HTTP security-headers middleware (CSP allowing Google Fonts + inline SVG `data:` favicon; HSTS in prod). | Stage 1 |
| **S2** | **Medium** | Missing rate limits on `POST /api/eval/token`, `POST /api/chat/stream`, and `/mcp`. | `routers/auth.py`, `routers/chat.py`, `mcp_server.py` | Apply existing `check_rate_limit()` per-IP / per-user / per-token. Document in-process limitation. | Stage 1 |
| **S3** | **Medium** | `validate_production_config()` does not enforce `https://` scheme on prod origins; `/docs`, `/redoc`, `/openapi.json` stay enabled in prod. | `backend/app/config.py`, `backend/app/main.py` | Enforce `https://` in prod; disable OpenAPI docs when `APP_ENV=production`. | Stage 1 |
| **S4** | **Low** | Missing `frontend/package-lock.json` prevents deterministic installs and `npm audit`. | `frontend/` | Commit `package-lock.json` and run `npm audit --omit=dev`. | Stage 1 |
| **S5** | **Low** | `_check_login_origin` permits omitted `Origin` header (supports CLI/tests). | `routers/session.py` | Document intentional compatibility; consider strictness if browser-only. | Info |
| **S6** | **Low** | Duplicate email returns `409 CONFLICT` (minor enumeration signal). | `routers/session.py` | Keep/document UX trade-off unless privacy hardening requested. | Info |
| **S7** | **Low** | `pytest` installed in production Docker image. | `backend/requirements.txt` | Optional split into `requirements-dev.txt`. | Stage 6 |
| **S8** | **Info** | External CVE/DAST scanners (`gitleaks`, `trivy`, `pip-audit`, `bandit`, `semgrep`, OWASP ZAP) absent locally. | Toolchain | Run when available or in CI before launch. | Stage 6 |

**Verified clean controls:** Zero secrets in working tree or Git history; zero `dangerouslySetInnerHTML`/`innerHTML`/`localStorage`/`sessionStorage` in `frontend/src/`; zero `subprocess`/`pickle`/`eval`/`exec`/f-string SQL in `backend/app/`; strict `is_mcp_path()` (`/mcp` & `/mcp/*` only, `/mcp-evil` returns `404`); `mcp:commerce` tokens rejected on `/api/session/login` (`403 SCOPE_FORBIDDEN`); non-root `appuser` (`uid=10001`).

---

## 10. Performance Findings (Measured vs Estimated)
| Metric | Value | Source |
|--------|-------|--------|
| `dist/index.html` | `1,250 B` (`0.70 kB` gzip) | `[MEASURED]` Vite build |
| `dist/assets/index-Ci6ku7QL.css` | `28,014 B` (`5.94 kB` gzip) | `[MEASURED]` Vite build |
| `dist/assets/index-p5OUS3p6.js` | `302,254 B` (`86.15 kB` gzip) | `[MEASURED]` Vite build |
| 6 food JPEGs (`frontend/public/images/`) | **`4,925,088 B` (`4.70 MiB` / `4.92 MB`)** (`770–939 KB` each) | `[MEASURED]` disk |
| Backend RAM (active pytest load) | **`209.4 MiB`** / `512 MiB` Railway Free cap | `[MEASURED]` `docker stats` |
| Backend RAM (idle, Phase 7.2) | **`86.22 MiB`** / `512 MiB` | `[MEASURED]` `docker stats` |
| PostgreSQL RAM | **`86.24 MiB`** (during pytest) / `76.66 MiB` (idle) | `[MEASURED]` `docker stats` |
| Frontend Vite dev RAM | **`84.02 MiB`** (removed in combined prod image) | `[MEASURED]` `docker stats` |
| Production Docker image | **`374 MB`** (`374,283,064 B`) | `[MEASURED]` Phase 7.3 build |
| PostgreSQL DB size (incl. indexes) | **`15 MB`** (`15,629,335 B`) | `[MEASURED]` Phase 7.2 `psql` |
| Image lazy loading (`loading="lazy"`) | **0** usages on `<img>` | `[MEASURED]` grep |

**Biggest perf win:** Compressing/resizing the 6 Stitch JPEGs to WebP (`~60–120 KB` each, saving **~4.2 MB**, ~85% reduction) + adding `loading="lazy"` and explicit `aspect-ratio` containers.

---

## 11. Functional Regression Results (Executed Read-Only)
| Command | Exit Code | Result |
|---------|-----------|--------|
| `docker compose exec -T backend pytest -v` | **`0`** | **58 passed, 0 failed, 0 skipped, 60 warnings** (131.22s) |
| `docker compose exec -T frontend npm run build` | **`0`** | `tsc --noEmit && vite build` passed (30.03s; `index-p5OUS3p6.js` `302.25 kB`, `index-Ci6ku7QL.css` `28.01 kB`) |
| `docker compose exec -T frontend node --experimental-strip-types --test tests/webauthn.test.mjs tests/mcp_and_format.test.mjs` | **`0`** | **11 passed, 0 failed, 0 skipped** (1,450 ms) |
| `docker compose exec -T backend alembic current` | **`0`** | `0008_phase6_security (head)` |

Warnings are non-blocking deprecations (Starlette `httpx`/`cookies`, Alembic `path_separator`, MCP `streamable_http_client`).

---

## 12. Existing Features That Must Be Preserved
- Exact **8 MCP tools** (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`) and immutable IDs (`R001`–`R120`, `D0001`–`D3000`).
- Immutable `data/source/twiggy_genie_v1/` and original ZIP unchanged; `Bhel Puri` / `Peanut Chikki` caveats and fail-closed `allergens_verified=False` policy.
- Exact `/api/eval/token` contract (`{"token":"..."}`).
- Separate `mcp:commerce` bearer tokens vs interactive browser sessions (`HttpOnly`, `SameSite=Strict`, `Secure`, CSRF, `Origin`).
- Real ES256 WebAuthn step-up ceremony for orders `> ₹2,000` (zero mock fallbacks).
- Order lifecycle `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` / `CANCELLED` (cancel allowed only in `PLACED`/`ACCEPTED`).
- Linear Alembic migration history `0001`–`0008`.
- Single-origin production Dockerfile, `start.sh`, `INTERNAL_MCP_URL`, and `ensure_catalog_seeded()`.

---

## 13. Recommended Stage 1–7 Implementation Sequence
1. **Stage 1 — Security Hardening & Lockfile (`S1–S4`):** HTTP security headers middleware, rate limits on `/api/eval/token` + `/api/chat/stream` + `/mcp`, prod `https://` scheme check + disable prod `/docs`, commit `frontend/package-lock.json` + run `npm audit`.
2. **Stage 2 — Brand Design System & Light/Dark Theme:** Shift tokens to **forest green, warm cream, muted gold**, add semantic CSS variables + `[data-theme="dark"]`, optimize 6 food images to WebP + lazy loading.
3. **Stage 3 — Restrained Motion & Micro-interactions:** Add `prefers-reduced-motion` global guard, `ToastStack`, `OdometerPrice`, SVG checkmark stroke-draw, collapsible accordion (MCP details/caveats), ink-spread theme toggle (View Transitions API).
4. **Stage 4 — Frontend Refactor & UX Polish:** Split `App.tsx` into focused hooks (`useAuthSession`, `useCart`, `useGenieStream`), auto-scroll chat stream, live preview expiry countdown, optional Welcome depth carousel.
5. **Stage 5 — Frontend Interaction Tests & Visual QA:** DOM/component tests + desktop/mobile visual verification of light & dark themes.
6. **Stage 6 — Pre-Launch Audit & Image Hygiene:** Split `requirements-dev.txt`, run external CVE/DAST scanners if installed, re-run isolated Docker production test.
7. **Stage 7 — Git Push, Zero-Cost Deployment & Evaluation Harness:** Push `main` to GitHub, deploy to Railway $0 Free Plan (fallback: Render Free + Neon Free), configure HTTPS secrets + optional `GROQ_API_KEY`, run live public verification.

---

## 14. Dependencies Between Stages
- Stage 1 is independent and unlocks safe public launch immediately.
- Stage 2 (tokens & dark theme) precedes Stage 3 (ink-spread dark-mode toggle & gold accents).
- Stage 4 (hooks refactor) simplifies Stage 5 tests.
- Stages 1–6 precede Stage 7 deployment.

---

## 15. Risks & Unresolved Questions
1. **Railway Trial → Free cliff (~25 Jan 2027):** 6 days before 31 Jan 2027 deadline; requires manual Free-plan switch + redeploy (keep Render Free + Neon Free fallback ready).
2. **Groq API key:** Decide whether live Groq LLM mode or deterministic offline fallback will run in production.
3. **No cart decrement MCP tool:** Adding decrement/remove requires an approved MCP contract decision — do not fake in UI.
4. **Single-origin domain:** Final `WEBAUTHN_RP_ID` and `https://` origins depend on the assigned deployment URL.

---

## 16. Explicitly Untested Areas
- External CVE scanners (`gitleaks`, `trivy`, `pip-audit`, `safety`, `semgrep`, `bandit`) and OWASP ZAP DAST (not installed locally).
- `npm audit` (blocked by missing `frontend/package-lock.json`).
- Live Groq LLM streaming (`GROQ_API_KEY` unset).
- Live hardware/virtual WebAuthn biometric assertion (`chrome_devtools` lacks CDP `WebAuthn.*` tools).
- Cloud deployment TLS termination, `X-Forwarded-For` proxy rate-limit keys, and cold-start timings on Railway/Render.

---

## 17. Files Inspected
- Root: `.env.example`, `.gitignore`, `.dockerignore`, `Dockerfile`, `docker-compose.yml`.
- Backend: `main.py`, `config.py`, `mcp_server.py`, `auth.py`, `browser_auth.py`, `webauthn.py`, `rate_limit.py`, `seed.py`, `startup.py`, `start.sh`, `routers/{auth,chat,orders,profile,session,webauthn}.py`, `tests/` (full pytest execution).
- Frontend: `index.html`, `src/index.css`, `src/App.tsx`, `src/types.ts`, `src/mcpClient.ts`, `src/webauthn.ts`, `src/components/{AuthGate,ShellHeader,UiPrimitives}.tsx`, `src/screens/*.tsx`, `public/images/*`, `dist/*`.

---

## 18. Integrity Confirmation
**No application code, configuration, dependencies, schemas, migrations, or MCP contracts were modified during Stage 0.** The only file added is `docs/STAGE_0_MASTER_AUDIT.md`.

---

## Final Stop Summary

- **Current project readiness:** Functionally solid & locally verified (**58/58** backend, **11/11** frontend, clean production image); **Conditionally Ready** pending Stage 1 security hardening (`S1–S4`) and final deployment configuration.
- **Top 10 highest-priority findings:**
  1. `S1` (Medium) — Missing HTTP security headers (`CSP`, `HSTS`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`).
  2. `S2` (Medium) — Missing rate limits on `POST /api/eval/token`, `POST /api/chat/stream`, `/mcp`.
  3. `S3` (Medium) — Enforce `https://` scheme in prod config & disable `/docs`, `/redoc`, `/openapi.json` in prod.
  4. `P1` (Medium) — `4.92 MB` unoptimized JPEGs in `frontend/public/images/` (no WebP, no `loading="lazy"`).
  5. `S4` (Low) — Missing `frontend/package-lock.json` (`npm audit` fails with `ENOLOCK`).
  6. `V1` (Low) — Current palette is burgundy/ivory/saffron; target is forest green / warm cream / muted gold + dark theme.
  7. `M1` (Low) — Zero `prefers-reduced-motion` rules; no `ToastStack`, `OdometerPrice`, or SVG checkmark draw.
  8. `F1` (Medium) — `App.tsx` (24.9 kB) bundles state, SSE, MCP, and WebAuthn logic; split into hooks.
  9. `T1` (Medium) — No frontend DOM/screen interaction tests yet.
  10. `O1` (Info) — Railway Trial → Free cliff (~25 Jan 2027) & `GROQ_API_KEY` decision before Stage 7.
- **Recommended Stage 1 scope:** Implement `S1–S4` only (security headers middleware, rate limits on `/api/eval/token` + `/api/chat/stream` + `/mcp`, prod `https://` validation + disable OpenAPI docs in prod, commit `frontend/package-lock.json` + run `npm audit`), plus focused tests.
- **Estimated complexity by workstream:**
  - Stage 1 (Security hardening & lockfile): **Low**
  - Stage 2 (Forest/cream/gold + dark theme + WebP images): **Medium**
  - Stage 3 (Restrained motion & reduced-motion): **Medium**
  - Stage 4 (`App.tsx` hook refactor & UX polish): **Medium**
  - Stage 5 (Frontend interaction tests & visual QA): **Medium**
  - Stage 6 (Pre-launch image hygiene & external scans): **Low–Medium**
  - Stage 7 (Zero-cost Railway / Render+Neon deployment): **Medium**
- **Exact files changed:** `docs/STAGE_0_MASTER_AUDIT.md` (new only).
- **Test results:** Backend `58 passed, 0 failed, 0 skipped` (exit `0`); Frontend build exit `0`; Frontend unit tests `11 passed, 0 failed` (exit `0`).
- **Remaining unknowns:** External CVE/DAST scan results, live Groq LLM behavior, live hardware/virtual WebAuthn ceremony, final cloud domain & Trial→Free transition timing.

**STOPPING HERE — awaiting explicit approval before starting Stage 1.**
