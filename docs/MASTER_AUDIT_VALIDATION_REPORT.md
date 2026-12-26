# Twiggy Genie — Independent Master Audit Validation Report

**Date:** 2026-12-26  
**Mode:** READ-ONLY validation gate. Zero application code, tests, dependencies, DB, migrations, dataset, MCP tools, auth/security config, or prior audit reports were modified.

---

## 1. Executive Verdict

**CONDITIONAL PASS — Summary Metrics & 2 Classifications Must Be Corrected.**

Programmatic parsing of `docs/MASTER_PRODUCT_REQUIREMENTS_AND_AUDIT.md` Section 4 proved that the **reported Section 1 summary totals do NOT match the actual table rows**. However, the **core technical evidence** (exact 8 MCP tools, `/api/cart` REST endpoints, absence of `GET /api/orders`, absence of `ErrorBoundary`, missing Address/Profile UIs, and `DEF-P2-001` hardcoded Bengaluru coordinates) **is confirmed directly from source code**.

---

## 2. Programmatic Row Count & Status Reconciliation (Reconciled)

| Metric | Original Section 1 | Reconciled & Corrected | Delta | Note |
|---|---:|---:|---:|---|
| **Total requirements** | 104 | **96** | **−8** | 0 duplicate IDs (`DUPLICATE_IDS: []`) |
| `IMPLEMENTED AND VERIFIED` | 41 | **50** | **+9** | Reconciled to exact Section 4 rows |
| `IMPLEMENTED BUT NOT VERIFIED` | 3 | **1** | **−2** | `REL-001` (`REL-004` reclassified to `NOT IMPLEMENTED`) |
| `PARTIALLY IMPLEMENTED` | 9 | **7** | **−2** | `AUTH-006`, `DISH-004`, `DIET-003`, `TECH-001`, `UX-003`, `UX-004`, `VAL-004` |
| `BROKEN` | 1 | **1** | **0** | `ADDR-003` (`DEF-P2-001`) |
| `NOT IMPLEMENTED` | 48 | **35** | **−13** | 34 original + `REL-004` (`5` mandatory + `2` launch + `28` ecosystem) |
| `NOT APPLICABLE` | 2 | **2** | **0** | `GENIE-004`, `PAY-001` |
| `NOT TESTED` (requirement-row level) | 0 | **0** | **0** | Plus `Stage 2 responsive visual matrix: 40/80 PASS, 40/80 NOT TESTED` |

### Additional Classification Corrections Found
1. **`REL-004` (Monitoring / alerting / backup-restore drill):** Listed as `IMPLEMENTED BUT NOT VERIFIED`, but no monitoring/alerting service or automated backup-restore drill exists in the repo → **should be `NOT IMPLEMENTED`**.
2. **`DIET-003` vs `PROF-002` (Edit profile preferences in UI):** Duplicate coverage of the same missing UI over `PATCH /api/profile`. One is marked `PARTIALLY IMPLEMENTED` (`DIET-003`) and the other `NOT IMPLEMENTED` (`PROF-002`). Consolidate or mark both `PARTIALLY IMPLEMENTED` (backend exists, UI missing).
3. **`ADDR-003` (`DEF-P2-001`):** Confirmed **`BROKEN`**, and upgraded in impact assessment (see Section 3).
4. **`EXPL-003` (Sort restaurants):** Marked `IMPLEMENTED AND VERIFIED` via live E2E (`Price low→high`), though automated unit test column says `NONE` — acceptable for browser-verified status, good candidate for a Stage 5 unit test.

---

## 3. Direct Source Verification of `DEF-P2-001` (`AuthGate.tsx`)

- **Location:** `frontend/src/components/AuthGate.tsx:79-93`
- **Actual code behavior:**
  ```ts
  if (mode === "register") {
    await fetch("/api/addresses", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${mcpToken}` },
      body: JSON.stringify({
        label: "Home",
        address_line: "100 MG Road",
        city: prof.city,
        lat: 12.9716,
        lng: 77.5946,
        is_default: true,
      }),
    });
  }
  ```
- **Verdict:** It is **BOTH a hardcoded default AND a forced location**, because:
  1. There is no address input field during registration.
  2. There is no Address Manager UI after login (`ADDR-002`).
  3. The `fetch("/api/addresses")` return status is **not checked** (`res.ok` ignored) — a failed call silently leaves the user with zero default address until `preview_order` fails later with `NOT_FOUND`.
- **Downstream ETA impact (`backend/app/commerce.py:93-101, 193-202`):**
  - `_estimate_eta()` computes `travel = max(5, round(_haversine_km(restaurant.lat, restaurant.lng, address.lat, address.lng) * 3))`.
  - `_address_snapshot()` freezes the wrong `address_line` and Bengaluru coordinates into `order_confirmations` and `orders`.
  - For non-Bengaluru cities (e.g., Delhi, Mumbai, Hyderabad, Pune, Chennai), the ETA calculation measures **inter-city distance** (~300–1,740 km → hundreds to thousands of minutes!).
- **Recommended classification:** Keep **P2 (`BROKEN`)**, or escalate within P2 as **first item to fix** (alongside checking `res.ok`).

---

## 4. Backend Address & Profile APIs vs Missing Frontend UI

Confirmed directly in `backend/app/routers/profile.py`:
- `GET /api/profile` (line 66)
- `PATCH /api/profile` (line 71)
- `POST /api/addresses` (line 89)
- `GET /api/addresses` (line 118)
- `GET /api/addresses/{address_id}` (line 132)
- `PATCH /api/addresses/{address_id}` (line 141)
- `DELETE /api/addresses/{address_id}` (line 172)
- `POST /api/addresses/{address_id}/default` (line 184)

**Missing frontend functionality:** Zero UI calls any of these endpoints except the single hardcoded `POST /api/addresses` on signup. Customers cannot view, add, edit, delete, or choose a default delivery address, and cannot edit their diet, allergens, or budget after registration.

---

## 5. Verification of `GET /api/orders` (`DEF-P2-002`)

Confirmed directly in `backend/app/routers/orders.py`:
- **Only 3 routes exist:**
  1. `GET /api/orders/confirmations/{confirmation_id}/review` (line 70)
  2. `POST /api/orders/confirmations/{confirmation_id}/review-nonce` (line 82)
  3. `POST /api/orders/high-value-approval` (line 98)
- **Result:** `GET /api/orders` is **completely absent** (not partially implemented and not exposed on another route). Order history cannot be listed after a page reload.

---

## 6. `ErrorBoundary` Coverage (`DEF-P2-005`)

- `Select-String` across all `frontend/src/**/*.tsx` for `ErrorBoundary`, `componentDidCatch`, `getDerivedStateFromError`: **0 matches**.
- `frontend/src/main.tsx:6-10` renders `<StrictMode><App /></StrictMode>` directly.
- **Runtime failure impact:** Any uncaught render exception inside any screen (`Welcome`, `Genie`, `Explore`, `Menu`, `Cart`, `Preview`, `Approval`, `Tracking`, `AuthGate`) or a malformed SSE/MCP payload shape reaching JSX unmounts the entire React tree and leaves the user with a **blank white/dark screen**.

---

## 7. Security Review of `DEF-P2-006` (Page Reload Loses In-Memory `mcpToken`)

- Keeping `mcpToken` strictly in memory (never in `localStorage`/`sessionStorage`/URLs) is **security-correct** and must **NOT** be weakened.
- **Optional secure alternative (if desired later):** Add a narrowly scoped `POST /api/session/mcp-token` endpoint authenticated strictly by the existing `HttpOnly SameSite=Strict` browser session cookie + strict `Origin` + `X-CSRF-Token` header that mints a fresh least-privilege `mcp:commerce` bearer token into React memory on page reload (after `GET /api/session/me`). This keeps zero tokens in JS-accessible web storage while preserving session continuity across F5 reloads.

---

## 8. Reconciliation: `40/80` Responsive Matrix vs `NOT TESTED: 0`

- These measure **two different granularities**:
  - Requirement table (`MASTER_PRODUCT_REQUIREMENTS_AND_AUDIT.md`): **`TECH-001`** is **one row**, rated `PARTIALLY IMPLEMENTED`, which is why the requirement-level `NOT TESTED` count is `0`.
  - Stage 2 visual matrix (`docs/STAGE_2_IMPLEMENTATION_REPORT.md`): **80 cells** (`8 screens × 2 themes × 5 viewports`), of which **`40 PASS`, `0 FAIL`, `40 NOT TESTED`**.
- **Transparency fix:** Do **not** cite `NOT TESTED: 0` without also stating `40/80 responsive matrix cells NOT TESTED`. Untested combinations are **not** verified.

---

## 9. Classification of the Actual `34` `NOT IMPLEMENTED` Requirements

*(Note: previous summary said 48; actual Section 4 count is **34**.)*

### A. Mandatory Customer Product Gaps (`5`)
- `ADDR-002` (P2) — Frontend address management UI
- `ORD-002` (P2) — Past & active orders history list (`GET /api/orders`)
- `PROF-002` (P2) — Frontend profile settings editor UI *(overlaps `DIET-003`)*
- `TECH-004` (P2) — React `ErrorBoundary` & offline banner
- `AUTH-005` (P2) — Forgot / reset password *(requires email delivery infrastructure; defer if no SMTP)*

### B. Competition-Specific Launch Gaps (`2`)
- `REL-002` (P1) — Live zero-cost HTTPS deployment (Railway Free / Render Free + Neon Free)
- `REL-003` (P1) — Evaluation harness executed against public HTTPS URL

### C. Optional Production Ecosystem Gaps (`27`)
`AUTH-007`, `BROWSE-004`, `DISH-002`, `DISH-003`, `EXPL-005`, `ADDR-004`, `INV-002`, `CHK-004`, `PAY-002`, `TRK-003`, `ORD-003`, `NOTIF-002`, `OFFER-001`, `OFFER-002`, `PROF-003`, `REV-002`, `VEND-001`, `VEND-002`, `SUP-001`, `SUP-002`, `SEC-005`, `EXT-001`, `EXT-002`, `EXT-003`, `EXT-004`, `ADM-001`, `ADM-002` *(plus `REL-004` once reclassified from `IMPLEMENTED BUT NOT VERIFIED` → `28` total)*.

---

## 10. Cart Remediation & Exact 8-Tool MCP Verification

Confirmed directly from source:
- **`backend/app/routers/cart.py`:** `GET /api/cart`, `PATCH /api/cart/items/{dish_id}`, `DELETE /api/cart/items/{dish_id}`, `DELETE /api/cart` — all authenticated via `get_current_auth` and delegated to `CommerceService`.
- **MCP surface (`backend/app/mcp_server.py`):** Exact 8 tools unchanged (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`). Verified by `test_mcp_tool_count_unchanged`.
- **Full suite previously verified:** `63/63` backend tests, `19/19` frontend tests, `tsc --noEmit && vite build`, and 10-step live Chrome E2E.

---

## 11. Ranked Implementation Sequence (Wait for Approval)

| Rank | Item | Dependencies | Acceptance Criteria |
|---:|---|---|---|
| **1** | Fix `DEF-P2-001` (`AuthGate.tsx`) | None | City-matched center coordinates + check `res.ok` + surface error if address creation fails; unit/E2E test for non-Bengaluru city ETA |
| **2** | Add `ErrorBoundary` (`DEF-P2-005`) | None | Uncaught render error shows clean recovery UI with Reload/Reset button; no blank screen |
| **3** | Add `id`/`name` to remaining 4 form fields (`DEF-P3-001`) | None | DevTools reports `0` missing `id`/`name` warnings |
| **4** | Add `GET /api/orders` + order history selector (`DEF-P2-002`) | None | Authenticated user sees only own past/active orders; cross-user blocked; persists across reload |
| **5** | Add Address Manager UI (`DEF-P2-003`) | `/api/addresses` | Full add/edit/delete/set-default UI wired with error handling & ownership safety |
| **6** | Add Profile Preferences Editor UI (`DEF-P2-004` / `DIET-003`) | `/api/profile` | Edit diet, allergen exclusions, budget; menu/cart immediately enforce updated profile |
| **7** | Optional: cookie-authorized `POST /api/session/mcp-token` (`DEF-P2-006`) | `browser_auth.py` | Reload restores session without storing any token in `localStorage`/`sessionStorage` |
| **8** | Stage 4/5/6/7: Refactor `App.tsx`, complete `40/80` matrix, rebuild prod `Dockerfile` (`REL-001`), zero-cost deploy (`REL-002`), eval harness (`REL-003`) | Ranks 1–6 | All tests green, `80/80` matrix accounted for, live HTTPS URL passes eval harness |
