# Twiggy Genie — Core Product Completeness Audit

**Date:** 2026-12-26  
**Scope:** Read-only audit of the actual repository (`backend/app/`, `frontend/src/`, `backend/tests/`, `frontend/tests/`) against the 20-step customer journey and the A–Z product benchmark.  
**Preservation note:** Stage 3 changes are preserved as-is. No additional animations are being added. Exact 8 MCP tool contract (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`) is preserved.

---

## 1. Executive Summary

Twiggy Genie has a strong security and transactional core (PBKDF2 auth, scoped tokens, HttpOnly cookie + CSRF + WebAuthn ES256 high-value approval, row-locked `OrderConfirmation` + `cart_hash`, idempotency fingerprint, strict diet/allergen fail-closed rules, and 8 MCP tools).

However, **critical customer-facing commerce operations are missing**, led by the user-reported defect: **there is no way to decrease quantity, remove an individual item, or clear the cart** — neither in the UI nor in the backend API.

---

## 2. Defect Register (Confirmed from Actual Source)

| ID | Sev | Screen / Workflow | Reproduction Steps | Expected Behavior | Actual Behavior | Root Cause | Files / Endpoints | Fix | Regression Tests |
|---|---|---|---|---|---|---|---|---|---|
| **CART-001** | **P1** | Active Cart / Remove item | Add dish(es) → Open Cart | Each item has an accessible remove button; clicking removes it and recalculates totals | Only a `+` button exists; no remove control | `commerce.py` lacks `remove_cart_item`; no `/api/cart` REST router exists; `ActiveCartScreen.tsx` has no button | `backend/app/commerce.py`, `backend/app/routers/cart.py` (missing), `frontend/src/screens/ActiveCartScreen.tsx`, `frontend/src/App.tsx` | Add `CommerceService.remove_cart_item`, `DELETE /api/cart/items/{dish_id}`, UI Remove button | Remove one of two items; remove final item → empty state; cross-user blocked |
| **CART-002** | **P1** | Active Cart / Decrease quantity | Add dish qty ≥ 2 → Open Cart | `-` button decrements qty; qty 0 removes the item cleanly | Only `+` exists; impossible to decrement | `commerce.py` lacks `set_cart_item_quantity`; no `PATCH /api/cart/items/{dish_id}` endpoint | `backend/app/commerce.py`, `backend/app/routers/cart.py` (missing), `frontend/src/screens/ActiveCartScreen.tsx` | Add `CommerceService.set_cart_item_quantity` (qty 0 deletes row; `<0` or `>25` rejected), `PATCH /api/cart/items/{dish_id}`, `-` stepper button | Decrement qty, qty 0 removes item, negative rejected, >25 rejected |
| **CART-003** | **P1** | Active Cart / Clear cart | Add items → Open Cart | Users can clear the entire cart with confirmation | No clear-cart button or endpoint | `commerce.py` lacks `clear_cart`; no `DELETE /api/cart` endpoint | `backend/app/commerce.py`, `backend/app/routers/cart.py` (missing), `frontend/src/screens/ActiveCartScreen.tsx` | Add `CommerceService.clear_cart`, `DELETE /api/cart`, UI "Clear cart" button with inline confirm | Clear cart empties rows, sets `restaurant_id=None`, resets totals to `0.00` |
| **CART-004** | **P1** | Preview / Edit cart after preview | Preview order → Go back → Mutate cart | Stale client `preview` / `hvReview` cleared immediately; server rejects stale token | Client keeps stale `preview` & `hvReview` in React state until server rejects `place_order` | `App.tsx` mutators (`handleAddDishById`, chat refresh) do not reset `preview`/`hvReview` | `frontend/src/App.tsx` | Clear `preview` & `hvReview` on every cart mutation (server `cart_hash` check remains authoritative) | Mutate cart after preview → preview cleared; old token rejected with `CART_MODIFIED` |
| **CART-005** | **P1** | Menu / Switch restaurant | Add item from Restaurant A → Open Restaurant B → Add item | Warn user and offer "Clear cart & add item" | Raw `RESTAURANT_MISMATCH` error toast with dead end | Frontend lacks conflict-resolution prompt wired to `DELETE /api/cart` + re-add | `frontend/src/App.tsx`, `frontend/src/screens/RestaurantMenuScreen.tsx` | Detect `RESTAURANT_MISMATCH` error, show accessible confirm dialog to replace cart cleanly | Switch restaurant, confirm replace → old items cleared, new item added |
| **CART-006** | **P2** | Active Cart / Rapid-click concurrency | Rapidly click `+`, `-`, `Remove`, `Clear` | Duplicate/overlapping requests prevented; UI always reflects authoritative server response | Only `addingDishId === item.dish_id` disables `+`; no cart-wide lock for `-`/`Remove`/`Clear` | Missing `cartBusy` / per-dish mutex in `App.tsx` | `frontend/src/App.tsx`, `frontend/src/screens/ActiveCartScreen.tsx` | Serialize cart mutations with `mutatingDishId` + `clearingCart` + server `SELECT ... FOR UPDATE` | Rapid clicks do not corrupt quantities or leave stale totals |
| **CART-007** | **P2** | Menu & Genie asides / Cart sync | Add items → View Menu or Genie sidebar | Sidebars reflect authoritative cart and allow quick navigation/editing | Sidebars show read-only summary with no `-`/`+`/remove controls | `RestaurantMenuScreen.tsx` & `GenieConversationScreen.tsx` render static list | `frontend/src/screens/RestaurantMenuScreen.tsx`, `frontend/src/screens/GenieConversationScreen.tsx` | Add compact quantity/remove controls in Menu aside and keep Genie aside synced via `cart` state | Mutate in Cart → Menu/Genie reflect exact updated items and totals |
| **DISC-001** | **P2** | Explore / Search & sort | Open Explore screen | Search by restaurant/cuisine name and sort by rating/price | Only cuisine chips & budget-friendly chip exist; no text search or sort | `DiscoveryScreen.tsx` lacks search input and sort control | `frontend/src/screens/DiscoveryScreen.tsx` | Add client-side instant search & sort (Rating, Price low-high, Name) over live MCP results | Filter by query, sort by rating/price, clear filters, no-results state |
| **ORDER-001** | **P2** | Orders / Order history | Place order → Reload page → Open Orders | Users can see their recent/past orders from server | Only single in-memory `order` state is displayed; reload shows "No active order" | No `GET /api/orders` list endpoint exists | `backend/app/routers/orders.py`, `backend/app/commerce.py`, `frontend/src/screens/OrderTrackingScreen.tsx` | Keep out of scope unless minimal; document cleanly as follow-up (or add read-only list later) | Documented |
| **ADDR-001** | **P2** | Checkout / Address management UI | Open Preview with no default address | User can add/select/delete delivery address in UI | Backend `/api/addresses` exists, but zero UI exists | Frontend never calls `/api/addresses` | `backend/app/routers/profile.py`, `frontend/src/App.tsx` | Documented for next slice (not blocking cart remediation) | Existing backend tests cover CRUD |
| **AUTH-001** | **P2** | Auth / Session restore on reload | Log in → Refresh browser | Session remains active or re-hydrates safely | Reload drops user back to `AuthGate` | `mcpToken` is intentionally in-memory only (security rule: never store in `localStorage`) | `frontend/src/App.tsx` | Preserve security invariant; document clearly as intentional tradeoff | Verified by design |
| **MENU-001** | **P3** | Menu / Dish customization & stock | Open dish card | Add-ons, special instructions, sold-out flags | Catalog dataset has fixed dishes without modifiers or stock counts | Source dataset schema (`data/source/`) omits modifiers/inventory | `data/source/` (immutable) | Out of scope (Level 3 production expansion) | Immutable dataset preserved |

---

## 3. Core 20-Step Customer Journey Matrix

Status uses exact evidence labels: **PASS** (implemented & verified), **FAIL** (missing or broken), **NOT IMPLEMENTED** (out-of-scope / Level 3), **NOT TESTED** (not yet re-run in this pass).

| # | Feature ID | Feature | Role | Screen | UI Control | Frontend Handler | API / MCP Endpoint | Backend Service | DB Operation | Auth | Error Handling | Automated Test | Status (Pre-Fix) | Priority |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | AUTH-001 | Register / Login / Logout | Customer | AuthGate / Header | Sign up, Sign in, Sign out | `AuthGate`, `handleLogout` | `POST /api/auth/register`, `/login-browser`, `/api/session/logout` | `routers/session.py` | Insert `users`, `user_profiles`, `browser_sessions`, `access_tokens`; revoke on logout | Verified | Verified | `test_phase6_security.py` | **PASS** | P0 |
| 2 | NAV-001 | Welcome & Navigation | Customer | WelcomeScreen / ShellHeader | Nav tabs, Cart pill, Theme toggle | `setScreen`, `handleToggleTheme` | N/A | N/A | N/A | Verified | Verified | `theme.test.mjs`, `motion.test.mjs` | **PASS** | P2 |
| 3 | DISC-001 | Restaurant discovery & search | Customer | DiscoveryScreen | Cuisine chips, budget chip | `loadRestaurants` | MCP `search_restaurants` | `CatalogService.find_restaurants` | `SELECT restaurants` | Verified | Verified | `test_mcp.py` | **FAIL** (no text search/sort) | P2 |
| 4 | DISC-002 | Restaurant filtering & sorting | Customer | DiscoveryScreen | Cuisine/price chips | `DiscoveryScreen` | MCP `search_restaurants` | `CatalogService.find_restaurants` | `SELECT restaurants` | Verified | Verified | `test_mcp.py` | **FAIL** (no sort control) | P2 |
| 5 | MENU-001 | Restaurant menu & dish details | Customer | RestaurantMenuScreen | Filter pills, dish cards | `openRestaurantMenu` | MCP `get_menu` | `CatalogService.get_menu` | `SELECT dishes` | Verified | Verified | `test_mcp.py` | **PASS** (no modifiers per dataset) | P1 |
| 6 | CART-001 | Add dish to cart | Customer | RestaurantMenuScreen | Add to cart button | `handleAddDish` | MCP `add_to_cart` | `CommerceService.add_to_cart` | `INSERT/UPDATE cart_items` | Verified | Verified | `test_commerce.py` | **PASS** | P1 |
| 7 | CART-002 | Increase cart quantity | Customer | ActiveCartScreen | `+` button | `handleAddDishById` | MCP `add_to_cart` | `CommerceService.add_to_cart` | `UPDATE cart_items` | Verified | Verified | `test_commerce.py` | **PASS** | P1 |
| 8 | CART-003 | Decrease cart quantity | Customer | ActiveCartScreen | **NONE** | **NONE** | **NONE** | **NONE** | **NONE** | N/A | N/A | NONE | **FAIL** | **P1** |
| 9 | CART-004 | Remove individual cart item | Customer | ActiveCartScreen | **NONE** | **NONE** | **NONE** | **NONE** | **NONE** | N/A | N/A | NONE | **FAIL** | **P1** |
| 10 | CART-005 | Clear entire cart | Customer | ActiveCartScreen | **NONE** | **NONE** | **NONE** | **NONE** | **NONE** | N/A | N/A | NONE | **FAIL** | **P1** |
| 11 | CART-006 | Empty-cart state | Customer | ActiveCartScreen | Explore kitchens button | `onAddMoreItems` | MCP `view_cart` | `CommerceService.view_cart` | `SELECT carts, cart_items` | Verified | Verified | `test_commerce.py` | **PASS** | P1 |
| 12 | CART-007 | Totals recalculation | Customer | ActiveCartScreen | Summary aside | `setCart(updated)` | MCP `view_cart` / `add_to_cart` | `_compute_totals` | Decimal server calc | Verified | Verified | `test_commerce.py` | **PASS** | P1 |
| 13 | CART-008 | Switch restaurant with existing cart | Customer | RestaurantMenuScreen | **No replace prompt** | `handleAddDishById` | MCP `add_to_cart` | `CommerceService.add_to_cart` | Raises `RESTAURANT_MISMATCH` | Verified | Partial | `test_commerce.py` | **FAIL** | **P1** |
| 14 | CART-009 | Edit cart after previewing order | Customer | OrderPreviewScreen / Cart | Edit cart button | `setScreen("cart")` | Server `cart_hash` check | `_revalidate_cart_against_confirmation` | Checks `order_confirmations` | Verified | Partial (UI stale) | `test_commerce.py` | **FAIL** (UI preview not cleared) | **P1** |
| 15 | ORD-001 | Order preview & confirmation | Customer | OrderPreviewScreen | Preview / Place order | `handlePreviewOrder`, `handlePlaceStandardOrder` | MCP `preview_order`, `place_order` | `CommerceService.preview_order`, `place_order` | `INSERT order_confirmations`, `orders` | Verified | Verified | `test_commerce.py` | **PASS** | P0 |
| 16 | ORD-002 | High-value approval (>₹2,000) | Customer | HighValueApprovalScreen | WebAuthn approve button | `handleApproveAndPlaceHighValue` | `GET review`, `POST review-nonce`, `/api/webauthn/approval/options`, `POST high-value-approval` | `CommerceService.approve_high_value`, `verify_high_value_assertion` | `INSERT high_value_approvals` | Verified | Verified | `test_phase6_security.py` | **PASS** | P0 |
| 17 | ORD-003 | Order placement & idempotency | Customer | OrderPreviewScreen | Place order | `handlePlaceStandardOrder` | MCP `place_order` | `CommerceService.place_order` | Unique `(user_id, idempotency_key)` + fingerprint | Verified | Verified | `test_commerce.py` | **PASS** | P0 |
| 18 | ORD-004 | Order tracking & cancellation | Customer | OrderTrackingScreen | Refresh / Cancel modal | `handleRefreshOrder`, `handleCancelOrder` | MCP `track_order`, `cancel_order` | `CommerceService.track_order`, `cancel_order` | `UPDATE orders`, `INSERT order_transitions` | Verified | Verified | `test_commerce.py` | **PASS** (current order only) | P1 |
| 19 | GEN-001 | Genie chat & multi-turn ordering | Customer | GenieConversationScreen | Chat input, tool trace | `handleSendChat` | `POST /api/chat/stream` | `agent.py` + MCP client | Uses 8 MCP tools | Verified | Verified | `test_phase5_agent_and_human_approval.py` | **PASS** | P1 |
| 20 | UX-001 | Loading, error, empty & retry states | Customer | All screens | Spinners, skeletons, ToastStack | `ToastStack`, `loading*` | N/A | N/A | N/A | N/A | Verified | `motion.test.mjs` | **PASS** | P2 |

---

## 4. A–Z Master Requirements Scope Summary

| Category | Level 1 / 2 Status | Notes |
|---|---|---|
| A — Auth & Account | Implemented (PBKDF2, register/login/logout, session rotation, rate limiting) | Forgot password / email reset / account deletion = Level 3 |
| B — Browse & Navigation | Implemented (Welcome, Explore, Genie, Cart, Orders, Theme, Toast) | Footer/legal/promos/recently ordered = Level 3 |
| C — Cart Management | **Remediating in Phase C** (add/increment existed; decrement/remove/clear/switch/stale-preview clearing missing) | Coupons = Level 3 |
| D — Dish Details | Core metadata implemented (veg, Jain, spice, prep, rating, allergens, caveats) | Add-ons/modifiers/sold-out = Level 3 (not in source dataset) |
| E — Explore & Discovery | Cuisine + budget chips + compare; **adding search & sort in Phase D** | GPS distance sort/pagination/typo tolerance = Level 3 |
| F — Dietary & Allergen Safety | Implemented fail-closed server-side (diet + allergen + Bhel Puri & Peanut Chikki caveats) | Complete for competition contract |
| G — Genie AI Assistant | Implemented with SSE streaming, visible MCP tool traces, offline fallback | Cart removal intentionally kept outside MCP (exact 8-tool contract) |
| H — Delivery Addresses | Backend `/api/addresses` CRUD complete | Frontend address management UI = follow-up P2 |
| I — Availability & Inventory | Restaurant `is_open` enforced at search, cart, preview, approval, placement | Dish-level stock = Level 3 |
| J — Checkout & Placement | Implemented (immutable preview snapshot, cart hash, TTL, idempotency, WebAuthn HV approval) | Complete |
| K — Payments & Billing | Simulated commerce (no real payment settlement) | Explicitly documented; real payment gateway = Level 3 |
| L — Live Order Tracking | Simulated exact lifecycle (`PLACED→ACCEPTED→PREPARING→OUT_FOR_DELIVERY→DELIVERED`) + `CANCELLED` | No fake GPS/rider data |
| M — Manage Orders & History | Current order tracking & cancellation implemented | Order history list (`GET /api/orders`) / reorder / receipt download = follow-up |
| N–Q — Notifications, Offers, Personalization, Reviews | Not implemented | Level 3 production expansion |
| R–S — Restaurant Panel & Support | Not implemented | Level 3 production expansion |
| T–W — Technical, UX, Validation, Security | Hardened (CSP, HSTS, rate limits, Decimal math, row locks, CSRF, WebAuthn, WebP, reduced motion) | Strong baseline |
| X–Z — Extras, Admin, Release | Competition launch readiness tracked separately in Phase 7 / Stage 6–7 docs | Out of scope for this remediation |
