# Competition MCP Commerce Tool Contracts (Implemented — Phase 4)

All **8** exact competition MCP tools are implemented over authenticated Streamable HTTP (`/mcp`). Every tool derives `user_id`, `profile`, and `delivery_address` strictly from the authenticated bearer token (never from LLM-supplied arguments).

| Tool | Input Schema | Output / Error Contract |
| --- | --- | --- |
| `search_restaurants` | `{ city?: str, cuisine?: str, open_only?: bool=true, max_price_band?: int, limit?: int=20 }` | Restaurants with `untrusted_description` and `data_trust="untrusted_catalog_text"`. |
| `get_menu` | `{ restaurant_id: str (^R\d{3}$), diet?: str, exclude_allergens?: str[], max_price?: int, min_spice?: int, max_spice?: int }` | Dishes with `name_trust`/`data_trust="untrusted_catalog_text"`, `allergens_verified=false`, and immutable-ID caveats. Enforces profile diet (rejects loosening) and unions profile allergens. |
| `add_to_cart` | `{ dish_id: str (^D\d{4}$), quantity: int=1 (>0) }` | Updated cart summary or `RESTAURANT_CLOSED`, `RESTAURANT_MISMATCH`, `DIET_VIOLATION`, `ALLERGEN_CONFLICT`, `NOT_FOUND`, `VALIDATION_ERROR`. |
| `view_cart` | `{}` | Items (keyed by `dish_id`), server `Decimal` subtotal/delivery_fee/platform_fee/tax_amount/total_amount, ETA, budget status, caveats, `allergens_verified=false`, `requires_high_value_approval` (`total > 2000`). |
| `preview_order` | `{ address_id?: UUID }` (defaults to user's default owned address) | Immutable preview snapshot, `cart_hash`, server totals, authenticated address, ETA, caveats, short-lived `confirmation_token`, `requires_high_value_approval`, `high_value_approval_endpoint` (when `total > 2000`). Never places an order. |
| `place_order` | `{ confirmation_token: str, idempotency_key: str, high_value_approval_token?: str }` | Created order record (`order_id`, status `PLACED`, immutable item snapshots, server totals, ETA, transitions) or `CONFIRMATION_REQUIRED`, `HIGH_VALUE_CONFIRMATION_REQUIRED`, `CONFIRMATION_EXPIRED`, `CONFIRMATION_ALREADY_USED`, `CART_MODIFIED`, `RESTAURANT_CLOSED`. |
| `track_order` | `{ order_id: UUID }` | Order status, immutable item snapshots, UTC transition history, ETA, or `NOT_FOUND` (missing or cross-user). |
| `cancel_order` | `{ order_id: UUID, reason?: str }` | Updated order status `CANCELLED` (allowed only in `PLACED` and `ACCEPTED`; rejected from `PREPARING` onwards with `INVALID_STATE`) or `NOT_FOUND`. |

## High-Value Approval Flow (`total > ₹2,000`, No 9th MCP Tool)

To preserve the exact 8-tool MCP contract while separating approval from MCP tool calls:

1. `preview_order` snapshots immutable `items_snapshot`, `address_snapshot`, `cart_hash`, and totals; returns `confirmation_token`, `requires_high_value_approval: true`, `high_value_review_endpoint`, and `high_value_nonce_endpoint` (does **not** issue a review nonce or high-value token).
2. Read-only REST **`GET /api/orders/confirmations/{confirmation_id}/review`** validates the confirmation and live cart hash/policy, then returns the exact items **exclusively from `items_snapshot`** (never mutates DB or issues a nonce).
3. Explicit state-changing REST **`POST /api/orders/confirmations/{confirmation_id}/review-nonce`** locks and revalidates confirmation + live cart hash/restaurant/prices/diet/allergens, then issues a single-use `human_approval_nonce` (SHA-256 hashed at rest).
4. Out-of-band REST **`POST /api/orders/high-value-approval`** revalidates the live cart against the immutable confirmation and requires:
   - `Authorization: Bearer <token>` (user ownership)
   - `confirmation_token`
   - `human_approval_nonce` (single-use; consumed atomically under lock)
   - `acknowledged_total` (exact match to server `total_amount`)
   - `acknowledged_cart_hash` (exact match to server `cart_hash`)
   - `human_consent: true`
   Returns a single-use `high_value_approval_token` bound to `(user_id, confirmation_id, cart_hash, total_amount, expires_at)`.
5. `place_order` verifies and atomically consumes **both** tokens in one PostgreSQL transaction; missing/invalid/expired/replayed high-value approval fails without consuming `confirmation_token`.

> **Honest trust-boundary limitation:** Because Phase 4 has no browser-session UI yet, REST bearer auth + out-of-band review nonce + echoed summary prevents direct MCP tool self-approval but **does NOT cryptographically prove human presence** if the same bearer token is exposed to an arbitrary HTTP client. Phase 5+ frontend must enforce a separate browser-authenticated session (HttpOnly SameSite cookie + CSRF token or WebAuthn/OTP) displaying the full review summary before issuing approval.

## Order Lifecycle & Simulator

- Exact lifecycle: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` (terminal `CANCELLED`).
- Cancellation allowed only in `PLACED` and `ACCEPTED`; rejected with `INVALID_STATE` from `PREPARING` onwards.
- Forward progression is implemented internally via `CommerceService.advance_order_status()` (not exposed as an MCP tool).
