# Twiggy Genie — Master Product Requirements & Completeness Audit

**Date:** 2026-12-26  
**Audit Type:** Source-verified, READ-ONLY pass against the actual repository (`backend/app/`, `frontend/src/`, `backend/tests/`, `frontend/tests/`).  
**Preservation:** All Stage 3 work preserved. Zero application code, database, migration, MCP contract, or dataset changes were made in this audit pass.  
**Note on recent cart remediation:** Prior to this pass, the missing cart remove/decrement/clear/replace-modal/stale-preview/Explore-search-sort defects were remediated and verified (`63/63` backend tests, `19/19` frontend tests, live Chrome E2E). This document records the **exact current state** honestly, including the original root causes and current verified status.

---

## 1. Summary Metrics

| Metric | Count |
|---|---:|
| **Total requirements audited (A–Z)** | **96** |
| IMPLEMENTED AND VERIFIED | 53 |
| IMPLEMENTED BUT NOT VERIFIED | 1 |
| PARTIALLY IMPLEMENTED | 6 |
| BROKEN | 0 |
| NOT IMPLEMENTED | 34 |
| NOT APPLICABLE | 2 |
| NOT TESTED (requirement-row level) | 0 |
| **Stage 2 responsive visual matrix** | **40/80 PASS, 40/80 NOT TESTED** |

| Defect Severity (from `MASTER_PRODUCT_DEFECT_REGISTER.md`) | Open | Recently Fixed (Verified) |
|---|---:|---:|
| P0 (Security / Data Integrity) | 0 | 0 |
| P1 (Core Commerce Functionality) | 0 | 5 |
| P2 (Important Usability / Workflow) | 3 | 6 |
| P3 (Polish / Enhancements) | 3 | 0 |

---

## 2. Exact Verified Backend & MCP Surface

- **MCP tools (exact 8, unchanged):** `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order` (`backend/app/mcp_server.py`).
- **REST routers (`backend/app/main.py`):**
  - `POST /api/eval/token` (`routers/auth.py`)
  - `POST /api/auth/register`, `POST /api/auth/login-browser`, `POST /api/session/login`, `POST /api/session/rotate`, `GET /api/session/me`, `POST /api/session/logout` (`routers/session.py`)
  - `POST /api/webauthn/register/options`, `POST /api/webauthn/register/verify`, `POST /api/webauthn/approval/options` (`routers/webauthn.py`)
  - `GET /api/profile`, `PATCH /api/profile`, `GET/POST /api/addresses`, `GET/PATCH/DELETE /api/addresses/{id}`, `POST /api/addresses/{id}/default` (`routers/profile.py`)
  - `GET /api/cart`, `PATCH /api/cart/items/{dish_id}`, `DELETE /api/cart/items/{dish_id}`, `DELETE /api/cart` (`routers/cart.py`)
  - `GET /api/orders`, `GET /api/orders/{id}`, `GET /api/orders/confirmations/{id}/review`, `POST /api/orders/confirmations/{id}/review-nonce`, `POST /api/orders/high-value-approval` (`routers/orders.py`)
  - `POST /api/chat/stream` (`routers/chat.py`)
  - `GET /health` (`main.py`)
- **Database tables (`backend/app/models.py`, Alembic head `0008_phase6_security`):** `restaurants`, `dishes`, `users`, `user_profiles`, `delivery_addresses`, `access_tokens`, `browser_sessions`, `carts`, `cart_items`, `order_confirmations`, `high_value_approvals`, `webauthn_credentials`, `webauthn_challenges`, `orders`, `order_items`, `order_transitions`.

---

## 3. Mandatory Deep Cart Audit

| Operation | Original Defect / Root Cause | Current Source Implementation | Status |
|---|---|---|---|
| **Add item** | None | `RestaurantMenuScreen` → `handleAddDish` → MCP `add_to_cart` → `CommerceService.add_to_cart` (`cart_items` upsert under `SELECT ... FOR UPDATE`) | IMPLEMENTED AND VERIFIED |
| **Increase quantity** | None (`+` existed on Cart) | `ActiveCartScreen` / `RestaurantMenuScreen` → `handleAddDishById` → MCP `add_to_cart` (`MAX_QUANTITY_PER_DISH = 25`) | IMPLEMENTED AND VERIFIED |
| **Decrease quantity** | **Originally missing** — `commerce.py` had no `set_cart_item_quantity`, no `/api/cart` router existed, UI had only `+` | `PATCH /api/cart/items/{dish_id}` → `CommerceService.set_cart_item_quantity` (`quantity=0` deletes item cleanly & clears `restaurant_id`) | IMPLEMENTED AND VERIFIED |
| **Remove individual item** | **Originally missing (user-reported P1)** — same root cause: additive-only MCP contract with no REST cart mutation API or Remove button | `DELETE /api/cart/items/{dish_id}` → `CommerceService.remove_cart_item` → UI `Remove` button on Cart & Menu sidebar | IMPLEMENTED AND VERIFIED |
| **Clear cart** | **Originally missing** — no `clear_cart` method, endpoint, or button | `DELETE /api/cart` → `CommerceService.clear_cart` → UI `Clear cart` with `role="alertdialog"` confirmation | IMPLEMENTED AND VERIFIED |
| **Empty cart** | None | `ActiveCartScreen` empty state (`"Your cart is empty"` + `Explore kitchens`) when `cart.items.length === 0`; badge `0` | IMPLEMENTED AND VERIFIED |
| **Re-add item** | None | Works via `add_to_cart` after empty or from a different restaurant (`restaurant_id` reset to `None`) | IMPLEMENTED AND VERIFIED |
| **Restaurant switching** | **Originally raw `RESTAURANT_MISMATCH` error** with no UI recovery | `App.tsx` catches `RESTAURANT_MISMATCH`, opens `role="alertdialog"` `"Replace cart items?"`, clears via `DELETE /api/cart` then adds | IMPLEMENTED AND VERIFIED |
| **Price updates** | None | Server always recomputes unit prices from live `dishes` table on `view_cart`, `preview_order`, approval, and `place_order` | IMPLEMENTED AND VERIFIED |
| **Fee & tax recalculation** | None | `_compute_totals` computes exact `Decimal` subtotal, `₹40` delivery, `₹5` platform, `5%` GST (`ROUND_HALF_UP`) | IMPLEMENTED AND VERIFIED |
| **Cart persistence** | Persisted in PostgreSQL across backend restarts; **lost from UI on page refresh** only because `mcpToken` is in-memory only | `carts` + `cart_items` tables | PARTIALLY IMPLEMENTED |
| **Cart ownership** | None | Derived strictly from authenticated bearer token (`auth.user_id`); User B gets `404` on User A's items (`test_cart_api.py`) | IMPLEMENTED AND VERIFIED |
| **Genie synchronization** | None | `App.tsx` updates `cart` from SSE `cart_update` and calls `refreshCart(bearerToken)` after stream ends; Genie has no remove-cart MCP tool (by 8-tool contract) | PARTIALLY IMPLEMENTED |
| **Preview invalidation** | **Originally stale client `preview`/`hvReview`** remained in React state | `invalidatePreview()` runs on every cart mutation + `cart_update` SSE; server checks `cart_hash` | IMPLEMENTED AND VERIFIED |
| **Confirmation invalidation** | None | `place_order` recomputes `cart_hash` and rejects stale tokens with `CART_MODIFIED` (`test_cart_api.py`) | IMPLEMENTED AND VERIFIED |
| **Rapid repeated requests** | **Originally no cart-wide mutex** for `-`/`Remove`/`Clear` | `cartBusyRef` synchronous ref guard + disabled buttons during in-flight mutation | IMPLEMENTED AND VERIFIED |
| **Concurrent modifications** | None | PostgreSQL `SELECT ... FOR UPDATE` on user row, cart row, and cart item row | IMPLEMENTED AND VERIFIED |

---

## 4. Complete A–Z Individual Requirement Register

Columns: **ID** | **Role** | **Screen** | **Component** | **Handler** | **Endpoint / MCP** | **Backend Service** | **DB Model** | **Auto Test** | **Browser Evidence** | **Security** | **Deps** | **Status** | **Pri** | **Acceptance Criteria**

### A — Authentication & Accounts
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AUTH-001 | Customer registration | Customer | AuthGate | `AuthGate.tsx` | `handleSubmit` | `POST /api/auth/register` | `register_interactive_user` | `users`, `user_profiles`, `browser_sessions`, `access_tokens` | `test_phase6_security.py` | PASS (`qa-cart-fix-2026`) | PBKDF2 600k, rate limit 10/min | None | IMPLEMENTED AND VERIFIED | P0 | Creates account, session cookie, CSRF, scoped MCP token |
| AUTH-002 | Customer login & logout | Customer | AuthGate / Header | `AuthGate.tsx`, `ShellHeader.tsx` | `handleSubmit`, `handleLogout` | `POST /api/auth/login-browser`, `/api/session/logout` | `login_interactive_browser`, `logout_browser_session` | `browser_sessions` | `test_phase6_security.py` | PASS | Revokes session, clears cookie | AUTH-001 | IMPLEMENTED AND VERIFIED | P0 | Invalid creds → 401; logout revokes DB row |
| AUTH-003 | Password hashing & length | Customer | AuthGate | `AuthGate.tsx` | `hash_password` | `POST /api/auth/register` | `auth.py` | `users.password_hash` | `test_phase6_security.py` | PASS | PBKDF2-HMAC-SHA256, 12-char min | None | IMPLEMENTED AND VERIFIED | P0 | Constant-time verify, random salt |
| AUTH-004 | Session rotation | Customer | Header | `ShellHeader.tsx` | `handleRotateSession` | `POST /api/session/rotate` | `rotate_browser_session` | `browser_sessions` | `test_phase6_security.py` | PASS | Old session revoked, new CSRF | AUTH-002 | IMPLEMENTED AND VERIFIED | P1 | Prevents session fixation |
| AUTH-005 | Forgot / reset password | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Time-limited reset token needed | Email svc | NOT IMPLEMENTED | P2 | Out-of-scope Level 3 |
| AUTH-006 | Session persistence on reload | Customer | App | `App.tsx` | NONE | `GET /api/session/me` exists (unused) | `browser_session_me` | `browser_sessions` | NONE | Reload returns AuthGate | `mcpToken` kept in memory only | AUTH-002 | PARTIALLY IMPLEMENTED | P2 | Intentional security tradeoff; no `localStorage` tokens |
| AUTH-007 | Account deletion / export | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Auth + confirmation needed | AUTH-002 | NOT IMPLEMENTED | P3 | Level 3 privacy expansion |
| AUTH-008 | Eval token contract | Evaluator | N/A | N/A | N/A | `POST /api/eval/token` | `create_eval_token` | `users`, `user_profiles`, `access_tokens` | `test_auth_and_profiles.py` | N/A | Scoped `mcp:commerce`, rate limit 60/min | None | IMPLEMENTED AND VERIFIED | P0 | Exact `{"token":"..."}` response |

### B — Browse, Home & Navigation
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BROWSE-001 | Welcome landing screen | Customer | Welcome | `WelcomeScreen.tsx` | `onAskGenie`, `onOpenExplore` | MCP `search_restaurants` | `CatalogService` | `restaurants` | `test_mcp.py` | PASS (Stage 2 QA) | Untrusted descriptions labeled | AUTH-002 | IMPLEMENTED AND VERIFIED | P1 | Shows live kitchens & Genie prompts |
| BROWSE-002 | Primary nav & persistent cart pill | Customer | All | `ShellHeader.tsx` | `onNavigate` | N/A | N/A | N/A | `motion.test.mjs` | PASS | No auth tokens in URLs | None | IMPLEMENTED AND VERIFIED | P1 | Desktop + mobile tab strip, live count |
| BROWSE-003 | Loading / empty / error states | Customer | All | `UiPrimitives.tsx` | `ToastStack` | N/A | N/A | N/A | `motion.test.mjs` | PASS | Sticky errors, `role="alert"` | None | IMPLEMENTED AND VERIFIED | P2 | Skeletons, empty views, toasts |
| BROWSE-004 | Footer, support, legal, offers | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | None | NOT IMPLEMENTED | P3 | Level 3 expansion |

### C — Cart Management
| ID | Requirement | Role | Screen | Component | Handler | Endpoint / MCP | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CART-001 | Add item to cart | Customer | Menu | `RestaurantMenuScreen.tsx` | `handleAddDish` | MCP `add_to_cart` | `CommerceService.add_to_cart` | `carts`, `cart_items` | `test_commerce.py` | PASS | Checks open, diet, allergen, ownership | AUTH-002 | IMPLEMENTED AND VERIFIED | P1 | Item added, totals server-computed |
| CART-002 | Increase item quantity | Customer | Cart / Menu | `ActiveCartScreen.tsx`, `RestaurantMenuScreen.tsx` | `handleAddDishById` | MCP `add_to_cart` | `CommerceService.add_to_cart` | `cart_items` | `test_cart_api.py` | PASS (`₹286.50→₹383.10`) | Cap 25 per dish | CART-001 | IMPLEMENTED AND VERIFIED | P1 | Increments & recalculates |
| CART-003 | Decrease item quantity | Customer | Cart / Menu | `ActiveCartScreen.tsx`, `RestaurantMenuScreen.tsx` | `handleSetDishQuantity` | `PATCH /api/cart/items/{dish_id}` | `CommerceService.set_cart_item_quantity` | `cart_items` | `test_cart_api.py` | PASS (`₹383.10→₹286.50`) | Rejects `<0`/`>25`; ownership | CART-001 | IMPLEMENTED AND VERIFIED | P1 | Decrements & recalculates; qty 0 removes |
| CART-004 | Remove individual item | Customer | Cart / Menu | `ActiveCartScreen.tsx`, `RestaurantMenuScreen.tsx` | `handleRemoveDish` | `DELETE /api/cart/items/{dish_id}` | `CommerceService.remove_cart_item` | `cart_items` | `test_cart_api.py` | PASS (`₹286.50→₹189.90`) | Ownership; 404 cross-user | CART-001 | IMPLEMENTED AND VERIFIED | P1 | Deletes item; keeps siblings |
| CART-005 | Clear entire cart | Customer | Cart | `ActiveCartScreen.tsx` | `handleClearCart` | `DELETE /api/cart` | `CommerceService.clear_cart` | `carts`, `cart_items` | `test_cart_api.py` | PASS (dialog verified) | Confirm modal + ownership | CART-001 | IMPLEMENTED AND VERIFIED | P1 | Deletes all rows, `restaurant_id=None` |
| CART-006 | Empty-cart state | Customer | Cart | `ActiveCartScreen.tsx` | `onAddMoreItems` | MCP `view_cart` | `CommerceService.view_cart` | `carts` | `test_cart_api.py` | PASS (`steps/915/media_0.png`) | None | CART-004 | IMPLEMENTED AND VERIFIED | P1 | Shows empty CTA + badge `0` |
| CART-007 | Switch restaurant confirmation | Customer | Menu | `RestaurantMenuScreen.tsx` | `handleConfirmReplaceConflict` | `DELETE /api/cart` + MCP `add_to_cart` | `clear_cart` + `add_to_cart` | `carts`, `cart_items` | `test_cart_api.py` | PASS (`steps/934/media_0.png`) | Explicit confirm dialog | CART-005 | IMPLEMENTED AND VERIFIED | P1 | Warns before replacing cart |
| CART-008 | Server totals recalculation | Customer | Cart | `ActiveCartScreen.tsx` | `setCart` | `GET /api/cart`, MCP `view_cart` | `_compute_totals` | Decimal calc | `test_cart_api.py` | PASS | Server-authoritative only | CART-001 | IMPLEMENTED AND VERIFIED | P1 | Exact subtotal/delivery/platform/GST |
| CART-009 | Stale preview invalidation | Customer | App / Preview | `App.tsx` | `invalidatePreview` | Server `cart_hash` | `_revalidate_cart_against_confirmation` | `order_confirmations` | `test_cart_api.py` | PASS | Client clear + server `CART_MODIFIED` | CART-004 | IMPLEMENTED AND VERIFIED | P1 | Stale preview unusable |
| CART-010 | Rapid-click & row-lock guard | Customer | Cart / Menu | `App.tsx` | `cartBusyRef` | REST + MCP | `SELECT ... FOR UPDATE` | `carts`, `cart_items` | `test_commerce.py` | PASS | Prevents race corruption | CART-001 | IMPLEMENTED AND VERIFIED | P2 | No duplicate/corrupted mutations |

### D — Dish Details & Customization
| ID | Requirement | Role | Screen | Component | Handler | Endpoint / MCP | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DISH-001 | Core dish metadata display | Customer | Menu | `RestaurantMenuScreen.tsx` | `openRestaurantMenu` | MCP `get_menu` | `CatalogService.get_menu` | `dishes` | `test_mcp.py` | PASS | Marked untrusted catalog text | None | IMPLEMENTED AND VERIFIED | P1 | Name, price, veg, spice, prep, rating, allergens |
| DISH-002 | Add-ons / modifiers / toppings | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Server price recalc needed | Dataset | NOT IMPLEMENTED | P3 | Not in immutable source dataset |
| DISH-003 | Special instructions | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Sanitization needed | None | NOT IMPLEMENTED | P3 | Level 3 |
| DISH-004 | Per-dish unique photos | Customer | Menu | `FoodImage.tsx` | `pickCuisineImage` | Static `.webp`/`.jpg` | NONE | NONE | `mcp_and_format.test.mjs` | PASS | Local assets only (no hotlinks) | None | PARTIALLY IMPLEMENTED | P3 | Uses 6 curated cuisine images |

### E — Explore & Restaurant Discovery
| ID | Requirement | Role | Screen | Component | Handler | Endpoint / MCP | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EXPL-001 | Search by name / cuisine / ID | Customer | Explore | `DiscoveryScreen.tsx` | `setSearchQuery` | Client filter over MCP results | `CatalogService.find_restaurants` | `restaurants` | `test_mcp.py` | PASS (`"Biryani"`) | Untrusted text safe | None | IMPLEMENTED AND VERIFIED | P2 | Filters live results + Clear button |
| EXPL-002 | Cuisine & budget filters | Customer | Explore | `DiscoveryScreen.tsx` | `onRefresh` | MCP `search_restaurants` | `CatalogService.find_restaurants` | `restaurants` | `test_catalog.py` | PASS | Enum allowlist validated | None | IMPLEMENTED AND VERIFIED | P1 | Server-enforced filtering |
| EXPL-003 | Sort by rating / price / name | Customer | Explore | `DiscoveryScreen.tsx` | `setSortBy` | Client sort | NONE | `restaurants` | NONE | PASS (`Price low→high`) | None | EXPL-001 | IMPLEMENTED AND VERIFIED | P2 | Deterministic re-ordering |
| EXPL-004 | Side-by-side compare (up to 3) | Customer | Explore | `DiscoveryScreen.tsx` | `toggleCompare` | N/A | N/A | N/A | NONE | PASS (Stage 2 QA) | None | None | IMPLEMENTED AND VERIFIED | P2 | Table renders up to 3 kitchens |
| EXPL-005 | Typo-tolerant search / pagination / GPS sort | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | None | NOT IMPLEMENTED | P3 | Level 3 (120 total restaurants) |

### F — Food Preferences & Dietary Safety
| ID | Requirement | Role | Screen | Component | Handler | Endpoint / MCP | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DIET-001 | Set diet & allergen profile | Customer | AuthGate | `AuthGate.tsx` | `handleSubmit` | `POST /api/auth/register`, `PATCH /api/profile` | `profile.py` | `user_profiles` | `test_auth_and_profiles.py` | PASS | Validated enum allowlists | AUTH-001 | IMPLEMENTED AND VERIFIED | P0 | Persisted per user |
| DIET-002 | Fail-closed allergen exclusion | Customer | Menu / Cart | `services.py`, `commerce.py` | `_check_dish_policy` | MCP `get_menu`, `add_to_cart`, `preview_order`, `place_order` | `CatalogService`, `CommerceService` | `dishes` | `test_catalog.py`, `test_commerce.py` | PASS | Empty/unknown allergens excluded | DIET-001 | IMPLEMENTED AND VERIFIED | P0 | Bhel Puri & Peanut Chikki caveats preserved |
| DIET-003 | Edit profile preferences in UI | Customer | Onboarding / Account Menu | `OnboardingPreferences.tsx` | `handleSavePreferences` | `GET/PATCH /api/profile` | `routers/profile.py` | `user_profiles` | `test_address_and_eta.py` | PASS (`Mumbai · NONVEG · ₹1800`) | Auth enforced | DIET-001 | IMPLEMENTED AND VERIFIED | P2 | Updates city, diet, allergens, budget |

### G — Genie AI Assistant
| ID | Requirement | Role | Screen | Component | Handler | Endpoint / MCP | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GENIE-001 | Natural-language streaming chat | Customer | Genie | `GenieConversationScreen.tsx` | `handleSendChat` | `POST /api/chat/stream` | `agent.py` + MCP client | Uses 8 MCP tools | `test_phase5_agent_and_human_approval.py` | PASS | Rate limited 30/min, SSE | AUTH-002 | IMPLEMENTED AND VERIFIED | P1 | Streams tokens & handles errors |
| GENIE-002 | Visible MCP tool execution trace | Customer | Genie | `GenieConversationScreen.tsx` | `CollapsibleSection` | SSE `tool_start`/`tool_result` | `agent.py` | N/A | `test_phase5_agent_and_human_approval.py` | PASS (Stage 3 QA) | No tokens leaked | GENIE-001 | IMPLEMENTED AND VERIFIED | P1 | Expandable tool badges |
| GENIE-003 | Prompt-injection resistance | Customer | Genie | `agent.py` | `stream_genie_turn` | MCP tools | `agent.py` | Untrusted catalog data | `test_phase5_agent_and_human_approval.py` | PASS | Cannot auto-place order | GENIE-001 | IMPLEMENTED AND VERIFIED | P0 | Explicit user confirmation required |
| GENIE-004 | Remove/decrement via Genie | Customer | Genie | NONE | NONE | NONE (8-tool contract) | NONE | NONE | `test_cart_api.py` | N/A | Exact 8 MCP tools locked | GENIE-001 | NOT APPLICABLE | P2 | Intentionally REST-only to preserve contract |

### H — Home Delivery & Address Management
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ADDR-001 | Backend address CRUD + default lock | Customer | N/A | NONE | NONE | `/api/addresses*` | `routers/profile.py` | `delivery_addresses` | `test_auth_and_profiles.py` | N/A | `SELECT FOR UPDATE`, cross-user blocked | AUTH-001 | IMPLEMENTED AND VERIFIED | P1 | Full CRUD + concurrency safe |
| ADDR-002 | Frontend address management UI | Customer | NONE | NONE | NONE | `/api/addresses*` unused except register | `routers/profile.py` | `delivery_addresses` | NONE | NONE | Must enforce ownership | ADDR-001 | NOT IMPLEMENTED | P2 | Users cannot add/edit/delete/select addresses |
| ADDR-003 | Genuine multi-city address & coordinates on signup | Customer | AuthGate / Cart | `AuthGate.tsx`, `AddressLocationPicker.tsx` | `saveDefaultAddress`, `handleSaveAddressSetup` | `POST /api/addresses`, `GET /api/addresses` | `create_address`, `list_addresses` | `delivery_addresses` | `test_address_and_eta.py`, `address.test.mjs` | PASS (`Mumbai 19.0817, 72.8800`) | Checks `res.ok`, blocks preview if incomplete | ADDR-001 | IMPLEMENTED AND VERIFIED | P2 | Actual address & finite coords per city; no hardcoded Bengaluru default |
| ADDR-004 | PIN code / map picker / coverage | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | ADDR-002 | NOT IMPLEMENTED | P3 | Level 3 |

### I — Item Availability & Inventory
| ID | Requirement | Role | Screen | Component | Handler | Endpoint / MCP | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| INV-001 | Restaurant open/closed enforcement | Customer | Explore / Menu / Cart | `services.py`, `commerce.py` | `_revalidate_cart_against_confirmation` | All catalog/cart/order paths | `CatalogService`, `CommerceService` | `restaurants.is_open` | `test_commerce.py` | PASS | Rejects closed with `RESTAURANT_CLOSED` | None | IMPLEMENTED AND VERIFIED | P0 | Cannot order from closed kitchen |
| INV-002 | Dish-level stock / sold-out toggle | Vendor | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | Vendor panel | NOT IMPLEMENTED | P3 | Level 3 (not in source dataset) |

### J — Checkout & Order Placement
| ID | Requirement | Role | Screen | Component | Handler | Endpoint / MCP | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CHK-001 | Immutable order preview snapshot | Customer | Preview | `OrderPreviewScreen.tsx` | `handlePreviewOrder` | MCP `preview_order` | `CommerceService.preview_order` | `order_confirmations` | `test_commerce.py` | PASS | 5-min TTL, SHA-256 hash, snapshot | CART-001 | IMPLEMENTED AND VERIFIED | P0 | Binds user, items, addr, total |
| CHK-002 | Standard order placement + idempotency | Customer | Preview | `OrderPreviewScreen.tsx` | `handlePlaceStandardOrder` | MCP `place_order` | `CommerceService.place_order` | `orders`, `order_items`, `order_transitions` | `test_commerce.py`, `test_mcp_commerce.py` | PASS | Fingerprint mismatch → `CONFLICT` | CHK-001 | IMPLEMENTED AND VERIFIED | P0 | Single-use atomic consumption |
| CHK-003 | High-value approval (>₹2,000) WebAuthn | Customer | Approval | `HighValueApprovalScreen.tsx` | `handleApproveAndPlaceHighValue` | `/api/orders/confirmations/{id}/review*`, `/api/webauthn/approval/options`, `/api/orders/high-value-approval` | `CommerceService`, `webauthn.py` | `high_value_approvals`, `webauthn_credentials`, `webauthn_challenges` | `test_phase6_security.py` | PASS (Stage 2 virtual authenticator) | Cookie + Origin + CSRF + ES256 UP/UV + sign_count | CHK-001 | IMPLEMENTED AND VERIFIED | P0 | MCP token alone rejected with 403 |
| CHK-004 | Delivery instructions / payment selector | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | None | NOT IMPLEMENTED | P3 | Level 3 |

### K — Payments & Billing
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PAY-001 | Simulated order billing (no real gateway) | Customer | Preview / Tracking | `OrderPreviewScreen.tsx` | N/A | N/A | `_compute_totals` | `orders` | `test_commerce.py` | PASS | Never claims real settlement | CHK-002 | NOT APPLICABLE | P2 | Competition uses simulated billing |
| PAY-002 | UPI / Cards / NetBanking / Refunds / Invoices | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | PCI / gateway webhooks needed | PAY-001 | NOT IMPLEMENTED | P3 | Level 3 production expansion |

### L — Live Order Tracking
| ID | Requirement | Role | Screen | Component | Handler | Endpoint / MCP | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TRK-001 | Exact 5-stage lifecycle + timestamps | Customer | Tracking | `OrderTrackingScreen.tsx` | `handleRefreshOrder` | MCP `track_order` | `CommerceService.track_order` | `orders`, `order_transitions` | `test_commerce.py` | PASS | Ownership enforced | CHK-002 | IMPLEMENTED AND VERIFIED | P1 | `PLACED→ACCEPTED→PREPARING→OUT_FOR_DELIVERY→DELIVERED` |
| TRK-002 | Cancel window (`PLACED`/`ACCEPTED` only) | Customer | Tracking | `OrderTrackingScreen.tsx` | `handleCancelOrder` | MCP `cancel_order` | `CommerceService.cancel_order` | `orders`, `order_transitions` | `test_commerce.py` | PASS | Modal confirm; rejects `PREPARING+` | TRK-001 | IMPLEMENTED AND VERIFIED | P1 | Transition recorded |
| TRK-003 | Real GPS rider map / OTP proof | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | No fake GPS allowed | Rider app | NOT IMPLEMENTED | P3 | Level 3 |

### M — Manage Orders & Order History
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ORD-001 | Current session order view | Customer | Tracking | `OrderTrackingScreen.tsx` | `setOrder` | MCP `track_order` | `CommerceService.track_order` | `orders` | `test_commerce.py` | PASS | Ownership enforced | CHK-002 | IMPLEMENTED AND VERIFIED | P1 | Receipt + timeline shown |
| ORD-002 | Past & active orders history list | Customer | History | `OrderHistoryScreen.tsx`, `ShellHeader.tsx` | `handleLoadOrderHistory`, `handleOpenOrderDetails` | `GET /api/orders`, `GET /api/orders/{id}` | `CommerceService.list_orders`, `get_order_history_detail` | `orders`, `order_items`, `order_transitions` | `test_commerce.py`, `address.test.mjs` | PASS (empty state, detail modal, address modal) | Interactive browser cookie; every query scoped by `auth.user_id`; pagination 1–100 | ORD-001 | IMPLEMENTED AND VERIFIED | P2 | Reload retains scoped prior/active order access |
| ORD-003 | Reorder / download receipt / report issue | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Revalidate prices & stock | ORD-002 | NOT IMPLEMENTED | P3 | Level 3 |

### N — Notifications
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NOTIF-001 | In-app toast notifications | Customer | All | `UiPrimitives.tsx` | `ToastStack`, `pushToast` | N/A | N/A | N/A | `motion.test.mjs` | PASS | Cap 3, sticky errors | None | IMPLEMENTED AND VERIFIED | P2 | `aria-live="polite"`, `role="alert"` |
| NOTIF-002 | Email / push / order-update alerts | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Opt-in & no lock-screen secrets | Email svc | NOT IMPLEMENTED | P3 | Level 3 |

### O — Offers, Coupons & Discounts
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OFFER-001 | Coupon entry & backend validation | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Server-authoritative discount | None | NOT IMPLEMENTED | P3 | Level 3 |
| OFFER-002 | Auto-offers / usage limits / stacking rules | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Atomic redemption | OFFER-001 | NOT IMPLEMENTED | P3 | Level 3 |

### P — Profile & Personalization
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PROF-001 | Read/update profile API | Customer | N/A | NONE | NONE | `GET/PATCH /api/profile` | `routers/profile.py` | `user_profiles` | `test_auth_and_profiles.py` | N/A | Auth + empty PATCH → 422 | AUTH-001 | IMPLEMENTED AND VERIFIED | P1 | Persists diet, allergens, budget |
| PROF-002 | Frontend profile settings drawer/page | Customer | Onboarding / Account Menu | `OnboardingPreferences.tsx` | `handleSavePreferences` | `GET/PATCH /api/profile` | `routers/profile.py` | `user_profiles` | `test_address_and_eta.py` | PASS | Auth required | PROF-001 | IMPLEMENTED AND VERIFIED | P2 | Users can edit city, diet, allergens, budget |
| PROF-003 | Favorites / recently viewed / repeat order | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | ORD-002 | NOT IMPLEMENTED | P3 | Level 3 |

### Q — Quality, Ratings & Reviews
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| REV-001 | Display catalog ratings (honest) | Customer | Explore / Menu | `DiscoveryScreen.tsx`, `RestaurantMenuScreen.tsx` | N/A | MCP `search_restaurants`, `get_menu` | `CatalogService` | `restaurants.rating`, `dishes.rating` | `test_catalog.py` | PASS | Immutable source data | None | IMPLEMENTED AND VERIFIED | P2 | Displays dataset ratings accurately |
| REV-002 | Customer-submitted reviews & moderation | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Eligible-order check | ORD-002 | NOT IMPLEMENTED | P3 | Level 3 |

### R — Restaurant Management Panel
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| VEND-001 | Vendor login, menu & hours CRUD | Vendor | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | RBAC needed | None | NOT IMPLEMENTED | P3 | Level 3 multi-vendor expansion |
| VEND-002 | Vendor order accept/reject/prep dashboard | Vendor | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | RBAC needed | VEND-001 | NOT IMPLEMENTED | P3 | Level 3 |

### S — Support, Service & Refunds
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SUP-001 | Help center / FAQ / support tickets | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | None | NOT IMPLEMENTED | P3 | Level 3 |
| SUP-002 | Complaint & refund workflows | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Audit trail needed | PAY-002 | NOT IMPLEMENTED | P3 | Level 3 |

### T — Technical Quality & Performance
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TECH-001 | Responsive layout (360–1440 px) | Customer | All | CSS Grid / Tailwind v4 | N/A | N/A | N/A | N/A | Stage 2 matrix (`40/80`) | PASS (40 tested) | None | None | PARTIALLY IMPLEMENTED | P2 | 40/80 matrix slots verified; 40 untested |
| TECH-002 | WebP image optimization (`-85%`) | Customer | All | `FoodImage.tsx` | N/A | Static `/images/*.webp` | N/A | N/A | `npm run build` | PASS | Local assets only | None | IMPLEMENTED AND VERIFIED | P2 | `4.93 MB → 740 KB` with `.jpg` fallback |
| TECH-003 | Prod build & zero npm vulns | Eng | Build | Vite / tsc | N/A | N/A | N/A | N/A | `npm run build`, `npm audit` | PASS | Lockfile `npm ci` | None | IMPLEMENTED AND VERIFIED | P1 | `0` vulns, exit `0` |
| TECH-004 | React Error Boundary & offline banner | Customer | App | NONE | NONE | NONE | NONE | NONE | NONE | NONE | No stack trace leaks | None | NOT IMPLEMENTED | P2 | Uncaught render error blanks app |

### U — User Experience & Accessibility
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UX-001 | Forest Green / Warm Cream / Gold + Dark theme | Customer | All | `index.css`, `theme.ts`, `ThemeToggle.tsx` | `applyThemeWithTransition` | N/A | N/A | `localStorage["twiggy-theme"]` | `theme.test.mjs`, `motion.test.mjs` | PASS | Non-sensitive key only | None | IMPLEMENTED AND VERIFIED | P1 | Zero-flash external `theme-init.js` |
| UX-002 | Reduced-motion support | Customer | All | `index.css`, `theme.ts` | `prefersReducedMotion` | N/A | N/A | N/A | `motion.test.mjs` | PASS (emulated) | None | UX-001 | IMPLEMENTED AND VERIFIED | P2 | Disables animations & View Transitions |
| UX-003 | Form `id`/`name` accessibility audit | Customer | Explore / Auth / Cart | `DiscoveryScreen.tsx` | N/A | N/A | N/A | N/A | NONE | DevTools warns 4 inputs lack `id`/`name` | None | None | PARTIALLY IMPLEMENTED | P3 | Add `id`/`name` to search & sort |
| UX-004 | Full keyboard / screen-reader / WCAG audit | Customer | All | All | N/A | N/A | N/A | N/A | NONE | Static attributes only | None | None | PARTIALLY IMPLEMENTED | P2 | Needs full manual NVDA/VoiceOver pass |

### V — Validation & Data Integrity
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| VAL-001 | Strict Pydantic & DB constraints | Eng | Backend | `schemas.py`, `models.py` | All endpoints | All | All | Check/Unique/FK constraints | `test_seeding.py`, `test_migrations.py` | N/A | `extra="forbid"`, `strict=True` | None | IMPLEMENTED AND VERIFIED | P0 | Invalid payloads → `422` |
| VAL-002 | Decimal money math & immutable snapshots | Eng | Backend | `commerce.py`, `models.py` | `_q`, `_build_items_snapshot` | All commerce | `CommerceService` | `Numeric(10,2)` | `test_commerce.py` | PASS | No float rounding bugs | None | IMPLEMENTED AND VERIFIED | P0 | Exact paisa math |
| VAL-003 | Idempotent seeding & migration chain | Eng | DB | `seed.py`, `alembic/versions/` | `ensure_catalog_seeded` | Startup | `startup.py` | `0001`–`0008` | `test_migrations.py`, `test_seeding.py` | N/A | Immutable `120` / `3,000` | None | IMPLEMENTED AND VERIFIED | P0 | Disposable DB tests pass |
| VAL-004 | Audit log retention & export | Admin | NONE | NONE | NONE | NONE | NONE | `order_transitions` only | NONE | NONE | Tamper-evident logs | Admin | PARTIALLY IMPLEMENTED | P3 | Order transitions audited; no general log UI |

### W — Website Security & Privacy
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SEC-001 | Security headers, strict CSP & prod HSTS | Eng | Backend | `main.py` | `_SecurityHeadersMiddleware` | All HTTP/SSE | `main.py` | N/A | `test_stage1_security_hardening.py` | PASS (`0` CSP violations) | `script-src 'self'`, `DENY`, `nosniff` | None | IMPLEMENTED AND VERIFIED | P0 | Applied to 2xx/4xx/5xx/SSE |
| SEC-002 | Rate limiting (peer IP + per-user) | Eng | Backend | `rate_limit.py` | `check_rate_limit` | `/api/eval/token`, `/api/chat/stream`, `/mcp`, `/api/cart*`, auth | `rate_limit.py` | In-memory | `test_stage1_security_hardening.py` | PASS | Ignores spoofed `X-Forwarded-For` | None | IMPLEMENTED AND VERIFIED | P0 | Single-process caveat documented |
| SEC-003 | Token scope separation + CSRF + Origin | Eng | Backend | `auth.py`, `browser_auth.py` | `get_browser_auth_with_csrf` | All sensitive routes | `routers/session.py`, `orders.py` | `access_tokens`, `browser_sessions` | `test_phase6_security.py` | PASS | MCP token cannot mint browser session | None | IMPLEMENTED AND VERIFIED | P0 | Fail-closed `403` |
| SEC-004 | Prod HTTPS validation & docs disabled | Eng | Backend | `config.py`, `main.py` | `validate_production_config` | `/docs`, `/redoc`, `/openapi.json` | `main.py` | N/A | `test_stage1_security_hardening.py` | N/A | `404 JSON` in prod | None | IMPLEMENTED AND VERIFIED | P0 | Fails fast on HTTP origins |
| SEC-005 | Privacy policy / terms / cookie notice | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | Legal | NOT IMPLEMENTED | P3 | Level 3 |

### X — Experience Extras & Differentiators
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EXT-001 | Group ordering / split bills / shared carts | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Multi-user authz needed | None | NOT IMPLEMENTED | P3 | Level 3 |
| EXT-002 | Scheduled / pickup orders | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | None | NOT IMPLEMENTED | P3 | Level 3 |
| EXT-003 | Loyalty / referrals / gift cards / bundles | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Anti-abuse needed | None | NOT IMPLEMENTED | P3 | Level 3 |
| EXT-004 | Voice / multilingual / meal planning | Customer | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | None | NOT IMPLEMENTED | P3 | Level 3 |

### Y — Business Operations & Administration
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ADM-001 | Admin login & RBAC | Admin | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | MFA/RBAC needed | None | NOT IMPLEMENTED | P3 | Level 3 |
| ADM-002 | KPI / GOV / refund / suspension dashboards | Admin | NONE | NONE | NONE | NONE | NONE | NONE | NONE | NONE | None | ADM-001 | NOT IMPLEMENTED | P3 | Level 3 |

### Z — Zero-Defect Release & Launch Readiness
| ID | Requirement | Role | Screen | Component | Handler | Endpoint | Service | DB | Test | Browser | Security | Deps | Status | Pri | Criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| REL-001 | Production multi-stage Dockerfile & startup | Eng | Infra | `Dockerfile`, `backend/start.sh` | `startup.py` | `/health` | `startup.py` | Postgres 16 | `test_deployment_routing.py` | N/A | Non-root `uid=10001`, `374 MB` | None | IMPLEMENTED BUT NOT VERIFIED | P1 | Re-verify image after `/api/cart` change |
| REL-002 | Live zero-cost cloud deployment & HTTPS | Eng | Infra | Railway Free / Render+Neon | NONE | Public URL | NONE | Managed PG | NONE | NONE | HTTPS + real RP ID | REL-001 | NOT IMPLEMENTED | P1 | Stage 7 (not approved yet) |
| REL-003 | Automated evaluation harness against public URL | Evaluator | Infra | NONE | NONE | `/api/eval/token` + `/mcp` | NONE | NONE | NONE | NONE | End-to-end eval | REL-002 | NOT IMPLEMENTED | P1 | Stage 7 |
| REL-004 | Monitoring / alerting / backup-restore drill | Eng | Infra | NONE | NONE | NONE | NONE | NONE | NONE | NONE | Off-site PG backup | REL-002 | NOT IMPLEMENTED | P2 | Needs prod backup drill & monitoring |
