# Twiggy Genie — DEF-P2-001 Remediation Report

**Date:** 2026-12-26  
**Defect:** `DEF-P2-001` (`ADDR-003`) — `AuthGate.tsx` previously hardcoded `"100 MG Road"` and Bengaluru coordinates (`12.9716, 77.5946`) for every newly registered user regardless of city, and ignored `POST /api/addresses` response status.  
**Scope:** Strictly `DEF-P2-001` only + Part A audit count reconciliation. Zero MCP tool, cart, order, auth architecture, or DB schema/migration changes.

---

## 1. Root Cause & Implemented Fix

- **Removed hardcoded defaults:** Eliminated `"100 MG Road"`, `12.9716`, and `77.5946` from `frontend/src/components/AuthGate.tsx`.
- **Genuine delivery address & coordinate collection (`frontend/src/components/AddressLocationPicker.tsx`, `frontend/src/addressValidation.ts`):**
  - Collects user's `label`, `address_line`, and explicit `(lat, lng)` during registration via:
    1. Browser Geolocation (`navigator.geolocation.getCurrentPosition`, surfacing actionable error if denied/unavailable without fabricating coordinates),
    2. Explicit clickable per-city coordinate grid (`pickPointFromGridClick`), or
    3. Explicit Latitude & Longitude inputs.
  - Switching cities clears any previously pinned coordinates so coordinates from one city are never silently reused in another.
- **Incomplete-address guard (`frontend/src/components/AuthGate.tsx`, `frontend/src/App.tsx`, `frontend/src/screens/ActiveCartScreen.tsx`):**
  - Users without coordinates can opt into keeping their address incomplete (`defaultAddress = null`); `ActiveCartScreen` displays `"Delivery location incomplete"` and disables `Preview order`, and `handlePreviewOrder()` opens the `"Set delivery address"` modal before calling `preview_order` (server `CommerceService._resolve_address` also rejects with `NOT_FOUND`).
- **Strict `res.ok` & error handling:**
  - `AuthGate.tsx` checks `addrRes.ok` on `POST /api/addresses` and `listRes.ok` on `GET /api/addresses` at login. If address creation fails after account creation, the user stays on an enforced `"Complete your delivery address"` step with actionable errors rather than silently entering the app with a missing default address.
- **Backend schema hardening (`backend/app/schemas.py`):**
  - `AddressCreateRequest` and `AddressUpdateRequest` reject blank/whitespace-only `label`/`address_line` and non-finite (`NaN`/`Inf`) coordinates with `422`.

---

## 2. Files Created / Modified

| File | Change |
|---|---|
| `backend/app/schemas.py` | Non-blank `label`/`address_line` and finite `lat`/`lng` validators on `AddressCreateRequest` & `AddressUpdateRequest` |
| `backend/tests/test_address_and_eta.py` *(new)* | Multi-city registration persistence, `422` validation, incomplete-address preview block, cross-user isolation, and saved-coordinate ETA check |
| `frontend/src/types.ts` | Added `DeliveryAddress` interface |
| `frontend/src/addressValidation.ts` *(new)* | Pure validation & city-grid coordinate helper (`validateDeliveryAddressDraft`, `pickPointFromGridClick`) |
| `frontend/src/components/AddressLocationPicker.tsx` *(new)* | Reusable address + geolocation + map-grid + coordinate input component |
| `frontend/src/components/AuthGate.tsx` | Replaced hardcoded Bengaluru address with genuine collection, `res.ok` checks, and pending-address fallback step |
| `frontend/src/screens/ActiveCartScreen.tsx` | Displays saved default address or `"Delivery location incomplete"` blocker disabling `Preview order` |
| `frontend/src/App.tsx` | Tracks `defaultAddress`, enforces address completion before `preview_order`, refreshes cart ETA on save |
| `frontend/tests/address.test.mjs` *(new)* | 4 unit tests for missing/invalid coordinates, multi-city validity, and city-grid bounds |

---

## 3. Exact Test Results

| Check | Command | Exit | Result |
|---|---|---|---|
| Full backend suite | `docker compose exec -T backend pytest -v` | `0` | **65 passed, 0 failed, 0 skipped, 63 warnings** (`76.97s`) |
| Frontend unit tests | `docker compose exec -T frontend node --experimental-strip-types --test tests/webauthn.test.mjs tests/mcp_and_format.test.mjs tests/theme.test.mjs tests/motion.test.mjs tests/address.test.mjs` | `0` | **23 passed, 0 failed, 0 skipped** (`701 ms`) |
| TypeScript + Vite prod build | `docker compose exec -T frontend npm run build` | `0` | **Clean** (`3.33s`; `index-QlsQe_nA.js` `331.51 kB` / `92.86 kB` gzip) |

---

## 4. Live Browser E2E Evidence (`http://localhost:5180`, `1280×800`)

1. **Empty defaults & validation guard (`steps/973/media_0.png`):** `Street / area address`, `Latitude`, and `Longitude` started empty. Submitting `Mumbai` signup without address/coords was blocked with `"Enter a complete street or area delivery address (at least 5 characters)."`
2. **Incomplete-address registration & Cart lock (`steps/991/media_0.png`):** Registered `qa-defp2-incomplete-2026@example.com` (`Mumbai`, `nonveg`, `5000`) with incomplete opt-in (`POST /api/auth/register` `201`, no premature `POST /api/addresses`). Added `1× Veg Dum Biryani` (`R068`, `₹287.55`); Cart showed `"Delivery location incomplete"` and disabled `"Set delivery location to preview"`.
3. **Mumbai map-grid pin & Order Preview (`steps/1009/media_0.png`):** Entered `Flat 12, Marine Drive, Mumbai`, clicked Mumbai map grid (`19.0817, 72.8800`), saved (`POST /api/addresses` `201`), Cart updated to `Deliver to: Home (Mumbai)` with `61 min` ETA, and `Preview order` displayed `Home · Flat 12, Marine Drive, Mumbai, Mumbai` (`61 min` ETA, `Place order (₹287.55)` enabled).
4. **Health:** **0** failed HTTP requests (`>=400`), **0** CSP violations, **0** app console errors, **0** DevTools issues. Recording: `recording_11.mp4`.
