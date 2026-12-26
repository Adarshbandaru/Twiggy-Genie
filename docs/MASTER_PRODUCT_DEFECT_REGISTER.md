# Twiggy Genie — Master Product Defect Register

**Date:** 2026-12-26  
**Source:** Verified directly against current code (`backend/app/`, `frontend/src/`) and live browser QA.  
**Rules:** Open defects are separated from recently fixed & verified defects. Nothing is fabricated or hidden.

---

## P0 — Security & Data Integrity

**0 open P0 defects.** Verified controls: PBKDF2-HMAC-SHA256 (`600,000` iterations), scoped opaque tokens (`mcp:commerce` vs `user:interactive`), HttpOnly `SameSite=Strict` cookies, Origin + CSRF enforcement, WebAuthn ES256 (`UP`/`UV`, RP ID, monotonic `sign_count`), fail-closed diet/allergen checks, `SELECT ... FOR UPDATE` row locks, immutable `OrderConfirmation` snapshot + `cart_hash`, idempotency fingerprint, strict CSP (`script-src 'self'`), prod HSTS & `/docs` disabled, and rate limiting ignoring spoofed `X-Forwarded-For`.

---

## P1 — Core Commerce Functionality

### Open P1 Defects
**0 open P1 defects** inside the Level 1 / Level 2 competition ordering scope.

### Recently Fixed & Verified P1 Defects (Preserved for Audit Traceability)

| ID | Defect | Original Root Cause | Verification Status |
|---|---|---|---|
| **DEF-P1-001** | Missing remove individual cart item (`CART-004`) | `commerce.py` had only `add_to_cart`/`view_cart`; no `/api/cart` REST router existed; `ActiveCartScreen.tsx` lacked a Remove button | **FIXED & VERIFIED** (`DELETE /api/cart/items/{dish_id}`, `test_cart_api.py`, live E2E `steps/898/media_0.png`) |
| **DEF-P1-002** | Missing decrease cart quantity (`CART-003`) | Same root cause: additive-only MCP contract with no REST quantity-update endpoint or `−` button | **FIXED & VERIFIED** (`PATCH /api/cart/items/{dish_id}`, qty `0` removes cleanly, live E2E `steps/915/media_0.png`) |
| **DEF-P1-003** | Missing clear entire cart (`CART-005`) | No `clear_cart` method, `DELETE /api/cart` endpoint, or confirmation modal | **FIXED & VERIFIED** (`DELETE /api/cart`, `alertdialog` confirm, live E2E) |
| **DEF-P1-004** | Stale client order preview after cart edit (`CART-009`) | `App.tsx` did not reset `preview`/`hvReview` when cart changed | **FIXED & VERIFIED** (`invalidatePreview()` on every cart mutation + `cart_update` SSE; server `CART_MODIFIED` check tested) |
| **DEF-P1-005** | Dead-end `RESTAURANT_MISMATCH` error when switching kitchens (`CART-007`) | UI showed raw error toast instead of offering replace-cart confirmation | **FIXED & VERIFIED** (`Replace cart items?` modal, live E2E `steps/934/media_0.png`) |

---

## P2 — Important Usability & Workflow Defects

### Open P2 Defects

| ID | Screen / Area | Reproduction Steps | Expected | Actual | Root Cause | Recommended Fix |
|---|---|---|---|---|---|---|
| **DEF-P2-002** | Orders / History (`ORD-002`) | Place order → reload browser → click `Orders` | Show past & active orders from DB | Shows `"No active order"` | No `GET /api/orders` list endpoint or history UI | Add read-only `GET /api/orders` + order list selector in `OrderTrackingScreen.tsx` |
| **DEF-P2-003** | Checkout / Addresses (`ADDR-002`) | Try to add/edit/delete/select a delivery address in the UI | Manage saved addresses before checkout | Single default address modal exists (`Set delivery address`); multi-address list/edit/delete UI still absent | Frontend only uses `POST /api/addresses` + `GET /api/addresses` | Add multi-address list/edit/delete UI in `AddressLocationPicker` / modal if needed |
| **DEF-P2-005** | App / Error Boundary (`TECH-004`) | Unhandled runtime render error in any React screen | Graceful fallback UI with retry | Uncaught React exception unmounts app root | No React `ErrorBoundary` component | Wrap `<div key={screen}>` in a minimal class `ErrorBoundary` |
| **DEF-P2-006** | Auth / Reload UX (`AUTH-006`) | Sign in → press F5 reload | Either keep session cleanly or explain clearly | Immediately returns to `AuthGate` | `mcpToken` intentionally kept in-memory only (security rule: never persist bearer tokens in `localStorage`) | Keep security rule; optionally add cookie-backed session notice or re-issue scoped token via `GET /api/session/me` flow in future |

### Recently Fixed & Verified P2 Defects

| ID | Defect | Verification Status |
|---|---|---|
| **DEF-P2-F01** | Rapid-click race lock missing for cart mutations (`CART-010`) | **FIXED & VERIFIED** (`cartBusyRef` + disabled controls + DB row locks) |
| **DEF-P2-F02** | Menu sticky `"Your selection"` aside read-only (`CART-007`) | **FIXED & VERIFIED** (compact `−`, qty, `+`, `Remove` controls added) |
| **DEF-P2-F03** | Explore lacked text search & sort dropdown (`EXPL-001`, `EXPL-003`) | **FIXED & VERIFIED** (search box, 4 sort modes, `Clear filters` button, live E2E) |
| **DEF-P2-001** | Hardcoded Bengaluru registration address (`100 MG Road`, `12.9716, 77.5946`) for all cities (`ADDR-003`) | **FIXED & VERIFIED** (`AddressLocationPicker`, `res.ok` checks, incomplete-address preview lock, `test_address_and_eta.py`, `address.test.mjs`, live Mumbai E2E) |
| **DEF-P2-004** | Missing Profile / Preferences Editor UI (`PROF-002`, `DIET-003`) & bloated single-form registration | **FIXED & VERIFIED** (Email+password Step 1, skippable Step 2 `OnboardingPreferences`, Account menu `"Dietary preferences"`, `PATCH /api/profile` city support, `66/66` backend, live E2E) |

---

## P3 — Polish & Minor Enhancements

| ID | Area | Issue | Recommended Fix |
|---|---|---|---|
| **DEF-P3-001** | Accessibility (`UX-003`) | Chrome DevTools reports 4 form inputs missing `id`/`name` (e.g., `DiscoveryScreen.tsx` search & sort) | Add explicit `id`/`name` attributes |
| **DEF-P3-002** | Responsive QA (`TECH-001`) | Stage 2 matrix covered `40/80` screen × theme × viewport slots (`0 FAIL`, `40 NOT TESTED`) | Capture remaining 40 slots in Stage 5 |
| **DEF-P3-003** | Deployment (`REL-001`) | Production Docker image built prior to `/api/cart` addition; needs rebuild & smoke check before launch | Rebuild root `Dockerfile` and smoke-test `/api/cart` in Stage 6/7 |
