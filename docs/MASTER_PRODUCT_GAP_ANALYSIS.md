# Twiggy Genie — Master Product Gap Analysis

**Date:** 2026-12-26  
**Baseline:** `docs/MASTER_PRODUCT_REQUIREMENTS_AND_AUDIT.md` (`96` requirements across A–Z; `Stage 2 responsive visual matrix: 40/80 PASS, 40/80 NOT TESTED`).

---

## 1. Readiness by Product Level

| Level | Description | Current Readiness | Key Remaining Gaps |
|---|---|---|---|
| **Level 1 — Mandatory Customer Ordering** | Auth, discovery, menu, complete cart, checkout, tracking, cancel, error handling, security | **Strong (cart now complete)** | `DEF-P2-001` (auto-address city coords), `DEF-P2-002` (order history list), `DEF-P2-003` (address manager UI), `DEF-P2-004` (profile editor UI), `DEF-P2-005` (React ErrorBoundary) |
| **Level 2 — Competition-Grade AI Commerce** | 8 MCP tools, SSE streaming, tool traces, dietary/allergen guardrails, WebAuthn HV approval, idempotency, public HTTPS deployment & eval harness | **Code complete locally; launch pending** | Rebuild prod Docker image (`REL-001`), live zero-cost cloud deployment (`REL-002`), eval harness run (`REL-003`), optional `GROQ_API_KEY` env configuration |
| **Level 3 — Production Multi-Vendor Ecosystem** | Real payments, live GPS riders, vendor/admin dashboards, coupons, reviews, dish modifiers, loyalty, support tickets, push/email alerts | **Out of scope (not implemented)** | Documented honestly as 28 optional ecosystem `NOT IMPLEMENTED` items (plus 5 mandatory & 2 launch gaps = 35 total `NOT IMPLEMENTED`); do not fabricate or mock these features |

---

## 2. Backend-Exists-But-No-UI Gaps (High-Value Quick Wins)

Three working, tested backend capabilities already exist in FastAPI with zero frontend screen wired up:

1. **Address Management (`ADDR-002`):** `GET/POST/PATCH/DELETE /api/addresses` + `/default` exist and are concurrency-tested (`test_auth_and_profiles.py`). Wiring a small Address Manager modal unlocks multi-address checkout and fixes the hardcoded Bengaluru address bug (`DEF-P2-001`).
2. **Profile Editing (`PROF-002`):** `GET/PATCH /api/profile` exist and are tested. Wiring a Profile Settings modal lets customers update diet, allergens, and budget after registration.
3. **Session Hydration (`AUTH-006`):** `GET /api/session/me` exists. Only keeping `mcpToken` in memory keeps reload dropping to `AuthGate` (intentional security tradeoff — keep it unless a short-lived cookie-authorized token-reissue endpoint is explicitly approved).

---

## 3. Recommended Priority Order (After Review Approval)

1. **Small P2 Fix Pack (recommended next, ~1 focused session):**
   - Fix `DEF-P2-001`: Map real city center coordinates on registration auto-address (and allow optional address line input).
   - Add `GET /api/orders` + order history list (`DEF-P2-002`).
   - Add minimal Address Manager UI (`DEF-P2-003`) & Profile Editor UI (`DEF-P2-004`).
   - Add React `ErrorBoundary` (`DEF-P2-005`) and form `id`/`name` attributes (`DEF-P3-001`).
2. **Stage 4 (as originally planned):** Refactor `App.tsx` into focused domain hooks.
3. **Stage 5 (QA Gate):** Finish remaining `40/80` responsive matrix, full keyboard/screen-reader accessibility audit, and cart/order frontend interaction tests.
4. **Stage 6 (Pre-Launch Hygiene):** Rebuild root production `Dockerfile` including `/api/cart`, run image smoke test, verify headers/CSP/HSTS.
5. **Stage 7 (Zero-Cost Launch):** Push to GitHub, deploy to Railway $0 Free Plan (or Render Free + Neon Free fallback), run competition evaluation harness against the public HTTPS URL.

---

## 4. Explicit Non-Goals (Avoid Scope Creep Before Competition Deadline)

Do **not** attempt before the 27 Dec 2026 submission deadline:
- Real payment gateway integration (UPI/cards/refunds)
- Real rider GPS tracking or delivery partner app
- Restaurant vendor dashboard or admin KPI panel
- Coupons, loyalty points, referrals, group ordering, or reviews
- Dish-level modifiers/inventory not present in the immutable `data/source/` dataset
