# Twiggy Genie — DEF-P2-001 Final Technical Acceptance Review

**Date:** 2026-12-26  
**Mode:** STRICTLY READ-ONLY inspection of the current working tree. Zero source edits, zero test runs, zero DB/migration changes.

---

## 1. Exact Files Inspected

- Frontend: `frontend/src/addressValidation.ts`, `frontend/src/components/AddressLocationPicker.tsx`, `frontend/src/components/AuthGate.tsx`, `frontend/src/App.tsx`, `frontend/src/screens/ActiveCartScreen.tsx`, `frontend/tests/address.test.mjs`
- Backend: `backend/app/schemas.py`, `backend/app/routers/profile.py`, `backend/app/commerce.py`, `backend/tests/test_address_and_eta.py` *(plus `backend/app/models.py` lines 140–169 referenced by `profile.py` for DB constraints)*

---

## 2. Source-Level Findings by Area

### A. Actual Address-to-Coordinate Accuracy
1. **City-grid coordinates (`addressValidation.ts:12-19, 95-108`):** `CITY_COORDINATE_BOUNDS` defines rectangular lat/lng bounding boxes for the 6 supported cities. `pickPointFromGridClick()` linearly maps `(normX, normY)` within that box. It is **not** a fixed single city-center point, **nor** is it a street-level map — it is an unlabeled rectangular coordinate grid, so pins are approximate locations within the city box rather than verified street coordinates.
2. **Browser geolocation (`AddressLocationPicker.tsx:35-60`):** `navigator.geolocation.getCurrentPosition()` reads the **device's current location**, which may differ from the typed delivery street address (e.g., ordering for another address or IP/Wi-Fi approximation).
3. **Manual coordinates vs address text:** Neither `validateDeliveryAddressDraft()` (`addressValidation.ts:50-89`) nor `AddressCreateRequest` (`schemas.py:165-199`) checks whether `(lat, lng)` lies inside `city` or matches `address_line`. Unrelated coordinates (e.g. Delhi coords with `city: "Mumbai"`, or `(0, 0)`) are accepted.
4. **Genuine geocoding / street map:** **None.** No geocoding API or map-tile selector exists (and CSP `connect-src 'self'` disallows third-party browser APIs).
5. **Location source labeling:** **Missing.** `AddressLocationPicker.tsx:120-124` shows `"No pin selected"` or raw `"lat, lng"` without stating whether coordinates came from `device_geolocation`, `city_grid`, or `manual_entry`.

### B. Backend Coordinate Validation (`backend/app/schemas.py`, `backend/app/routers/profile.py`)
- **Enforced:**
  - `lat` in `[-90.0, 90.0]` and `lng` in `[-180.0, 180.0]` (`schemas.py:170-171, 200-201`).
  - `math.isfinite(value)` rejects `NaN`/`Inf` (`schemas.py:181-185, 212-217`).
  - `validate_non_blank` strips and rejects whitespace-only `label` and `address_line` (`schemas.py:174-179, 205-210`).
  - `city` validated against `ALLOWED_CITIES` (`schemas.py:187-192, 219-225`).
  - `AddressCreateRequest` requires `lat` and `lng`; missing coordinates return `422` regardless of frontend behavior.
- **Missing server-side checks:**
  - No server-side check that `(lat, lng)` falls within the selected `city` bounding box.
  - `min_length=1` on `address_line` (`schemas.py:168`) allows 1-char strings like `"x"` (whereas frontend requires `>= 5`).

### C. Address Persistence & Ownership (`models.py`, `routers/profile.py`, `AuthGate.tsx`, `App.tsx`)
- **Database constraint:** `delivery_addresses.lat` and `delivery_addresses.lng` are `Float, nullable=False` (`models.py:155-156`), with partial unique index `uq_delivery_addresses_user_default` (`is_default IS TRUE` per `user_id`).
- **Complete registration flow:** `AuthGate.tsx:76-103` validates locally and calls `POST /api/addresses` (`is_default: true`), checking `addrRes.ok`. Row persists in PostgreSQL, survives page refresh (in DB) and logout/re-login (`AuthGate.tsx:184-190` calls `GET /api/addresses` on login).
- **Incomplete registration flow (`deferCoordinates`):** Does **not** insert any `delivery_addresses` row. `defaultAddress = null` and `addressDraft` live **only in React state** (`App.tsx:66-74`) and are lost on page refresh. On re-login, `GET /api/addresses` returns `[]` → `defaultAddress = null`, keeping checkout locked until saved.
- **Failed `POST /api/addresses` after `/api/auth/register`:** `AuthGate.tsx:170-175` holds the user in `pendingAuth` (`Complete your delivery address`) and displays the backend error instead of falsely reporting complete registration.
- **Cross-user isolation:** `routers/profile.py:42-50` queries `DeliveryAddress.id == address_id, DeliveryAddress.user_id == user_id`; `SELECT ... FOR UPDATE` on `User` serializes default-address switches (`routers/profile.py:35-40`).

### D. Order Preview & ETA Integrity (`backend/app/commerce.py`)
- Flow: Authenticated `user_id` → `CommerceService.preview_order()` (`commerce.py:497-557`) → `_resolve_address(user_id, address_id)` (`commerce.py:266-285`) → `_estimate_eta(restaurant, items, address)` (`commerce.py:93-101`) → `_address_snapshot(address)` (`commerce.py:193-202`) → `OrderConfirmation.address_snapshot` + `address_hash` + `cart_hash`.
- `_resolve_address` enforces `DeliveryAddress.user_id == user_id` and raises `CommerceError("NOT_FOUND", ...)` if no default address exists.
- Direct MCP `preview_order` calls invoke the exact same `CommerceService.preview_order()` and **cannot** bypass missing-address or ownership checks.

### E. Test Quality
- **`backend/tests/test_address_and_eta.py` (genuinely proves backend behavior):**
  - Proves multi-city `POST /api/addresses` + `GET /api/addresses` persistence (`Mumbai`, `Delhi`, `Hyderabad`), `422` on blank/missing/out-of-range coords, `NOT_FOUND` blocking `preview_order` when no address exists, cross-user `GET /api/addresses/{id}` `404`, and realistic `< 60 min` Delhi ETA.
  - **Missing backend tests:** `NaN`/`Inf` payload test, `preview_order(address_id=other_user_addr_id)` direct call test, and `city`-vs-`(lat, lng)` mismatch test (currently unchecked by backend).
- **`frontend/tests/address.test.mjs` (helper unit tests only):**
  - Tests `validateDeliveryAddressDraft` and `pickPointFromGridClick` in isolation.
  - Does **not** test `AuthGate.tsx` `pendingAuth` / `!addrRes.ok` UI recovery or `App.tsx` modal flow automatically (covered only by manual/live browser E2E `recording_11.mp4`).

---

## 3. Verified Facts vs Assumptions

- **Verified:** Hardcoded `"100 MG Road"`, `12.9716`, `77.5946` are completely removed; `res.ok` is checked on every `/api/addresses` call; incomplete addresses cannot pass `ActiveCartScreen` or `CommerceService.preview_order`; ETA uses saved `DeliveryAddress` coordinates; cross-user isolation is enforced server-side.
- **Unproven / Limitation:** Street-level address-to-coordinate accuracy is **not** verified against real streets/geocoding because no geocoder or street map exists and server validation does not check whether `(lat, lng)` lies inside `city`.

---

## 4. Acceptance Decision Matrix

| Criterion | Result | Basis |
|---|---|---|
| Hardcoded Bengaluru defaults removed | **PASS** | Removed from `AuthGate.tsx`; empty initial draft |
| Real address collection | **PASS** | `AddressLocationPicker` collects label, street, coords + `res.ok` checks |
| Address-coordinate accuracy | **CONDITIONAL PASS** | Approximate city-grid / device GPS / manual entry; no street geocoder or server city-bounds check |
| Backend geographic validation | **CONDITIONAL PASS** | Finite `[-90,90]`/`[-180,180]` + non-blank enforced; missing server `city` bounding-box check |
| Persistent complete address | **PASS** | Stored in `delivery_addresses`, loaded via `GET /api/addresses` |
| Incomplete address cannot place orders | **PASS** | UI blocks `Preview order`; server `preview_order` rejects with `NOT_FOUND` |
| Cross-user isolation | **PASS** | `user_id` scoped in `profile.py` & `commerce.py` |
| ETA uses authenticated saved address | **PASS** | `_estimate_eta` & `_address_snapshot` use `DeliveryAddress` |
| Tests substantiate claims | **PASS** *(for implemented scope)* | Backend `test_address_and_eta.py` + helper unit tests + E2E; no frontend RTL component test for `pendingAuth` |

### **Final Verdict: `CONDITIONAL PASS`**
Because street-level address-to-coordinate accuracy is unproven (approximate city grid / unchecked manual coordinates / no geocoder), an overall `PASS` cannot be issued per acceptance rules.

---

## 5. Smallest Necessary Follow-Up Work (If Approved)
1. Add server-side `city` bounding-box validation in `schemas.py` (`CITY_COORDINATE_BOUNDS`) so `city: "Mumbai"` cannot be saved with Delhi or `(0, 0)` coordinates.
2. Track and display coordinate source (`device_geolocation` vs `city_grid` vs `manual_entry`) in `AddressLocationPicker.tsx` so users know precision level.
3. Optional (later): Integrate a self-hosted/local locality gazetteer or approved geocoding service if street-level coordinate verification is required.
