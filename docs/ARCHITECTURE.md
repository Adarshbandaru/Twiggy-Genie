# Twiggy Genie v1 — Target Architecture & Competition Contract

> **Implementation status (through Phase 4):** Catalog layer, PostgreSQL/SQLAlchemy/Alembic migrations (`0001`–`0004`), opaque bearer-token auth, `POST /api/eval/token`, profile/address APIs, `POST /api/orders/high-value-approval`, transactional commerce engine, deterministic order lifecycle simulator, and all 8 competition MCP tools on `/mcp` are implemented. Genie LLM agent, Groq adapter, streaming UI, and evaluation harness are scheduled for Phase 5+.

## 1. High-Level Architecture

```mermaid
flowchart LR
    U["User / Eval Harness"] --> UI["Streaming UI (SSE — Phase 5+)"]
    U --> EV["POST /api/eval/token"]
    UI --> G["Genie Agent Orchestrator (Phase 5+)"]
    G --> L["LLM via Provider Adapter (Groq)"]
    G --> MC["MCP Client (Streamable HTTP)"]
    MC -->|"Authorization: Bearer <token>"| MCP["Remote Streamable HTTP MCP Server (/mcp)"]
    MCP --> API["Twiggy Commerce Core & Policy Engine"]
    API --> CAT[("Read-Only Seeded Catalog\nR001..R120, D0001..D3000")]
    API --> ST[("Users / Profiles / Addresses / Tokens\n+ Cart / Order / Confirmation Store")]
    API --> SIM["Order Lifecycle Simulator (Phase 4+)"]
    API --> ETA["ETA Calculator\n(prep_minutes + Haversine travel)"]
```

## 2. Authentication, Identity & `/api/eval/token`

- **Per-user bearer authentication:** All protected REST and `/mcp` calls require `Authorization: Bearer <token>`.
- **Token format & storage:** Opaque 256-bit cryptographically random bearer tokens (`secrets.token_urlsafe(32)`). **Only SHA-256 hex digests** are stored in `access_tokens.token_hash`; plaintext tokens are never persisted or logged. Default expiry is 24 hours (`TOKEN_TTL_HOURS`), with explicit `expires_at` and `revoked_at` checks.
- **`POST /api/eval/token`:**
  - Accepts strict JSON with exact required fields (`strict=True`, `extra="forbid"`):
    ```json
    {
      "diet": "veg | jain | eggetarian | nonveg",
      "allergens": [],
      "city": "Hyderabad",
      "budget": 500
    }
    ```
  - No extra headers or credentials required.
  - Creates a fresh `User`, `UserProfile`, and `AccessToken` per valid request.
  - Returns exact response shape:
    ```json
    {"token": "<opaque_256bit_token>"}
    ```
- **Zero-trust identity rule:** Server derives `user_id`, active cart ownership, `diet`, `allergens`, `budget`, and `delivery_address` strictly from the authenticated bearer token / PostgreSQL profile store.
  - **Never** trust LLM-supplied or tool-argument-supplied `user_id`, `session_id`, `delivery_address`, `price`, `total`, or `confirmed=true` flags.
  - Reject missing/invalid/expired/revoked tokens with `401 UNAUTHORIZED` and cross-user resource access with `403`/`404`.
- **MCP transport security:** `TransportSecuritySettings(enable_dns_rebinding_protection=True)` with env-configured `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS`.

## 3. Exact Competition MCP Tool Contract (Streamable HTTP)

Remote MCP server exposes these exact 8 tools over Streamable HTTP (Phase 3 implements `search_restaurants` and `get_menu`; the six commerce tools remain intentionally unexposed until Phase 4+ — see `docs/MCP_COMMERCE_TOOL_CONTRACTS.md`):

| Tool Name | Status | Purpose & Key Contract Rules |
| --- | --- | --- |
| `search_restaurants` | **Implemented (Phase 3)** | Discover restaurants by `city?`, `cuisine?`, `open_only=true`, `max_price_band?`, `limit`. Defaults city from authenticated profile. Never trusts restaurant `name` as cuisine proxy. Exposes descriptions strictly as `untrusted_description` with `data_trust="untrusted_catalog_text"`. |
| `get_menu` | **Implemented (Phase 3)** | Retrieve menu for `restaurant_id` (`^R\d{3}$`) with optional `diet?`, `exclude_allergens?`, `max_price?`, `min_spice?`, `max_spice?`. Preserves immutable `D0001`–`D3000` IDs. Enforces authoritative profile diet (rejects loosening) and unions profile allergens (cannot be dropped). Exposes `untrusted_description` on restaurant and `name_trust`/`data_trust="untrusted_catalog_text"` on dishes. Marks `allergens_verified=false` and attaches caveats (`possible_unlisted_gluten`, `strict_jain_review_peanut`). |
| `add_to_cart` | Phase 4+ | Add `dish_id` and `quantity` (> 0) to authenticated user's cart. Keys strictly by `dish.id`. Rejects `is_open=false` (`RESTAURANT_CLOSED`), diet violations, and allergen conflicts. Server computes prices. |
| `view_cart` | Phase 4+ | Return authenticated user's cart: items keyed by `dish_id`, server subtotal/fees/total, ETA, budget status, caveats, and `requires_high_value_approval` (`total > 2000`). |
| `preview_order` | Phase 4+ | Snapshot cart hash, server-computed total, authenticated `delivery_address`, ETA, and caveats. Issues short-lived confirmation token bound to `(user_id, cart_hash, address_hash, expires_at)`. Does not place an order. |
| `place_order` | Phase 4+ | Commit order from previewed cart. Requires valid `confirmation_token`, matching `cart_hash`, user ownership, unexpired single-use token, `idempotency_key`, `is_open=true`, and re-verified diet/allergen rules. If `total > 2000` INR, additionally requires a separate `high_value_approval_token`. |
| `track_order` | Phase 4+ | Fetch lifecycle status & ETA for `order_id` owned by authenticated user. |
| `cancel_order` | Phase 4+ | Cancel an owned order only while in `PLACED` or `ACCEPTED`. Rejects cancellation from `PREPARING` onwards with `INVALID_STATE`. |

## 4. Server-Enforced Confirmation State Machine (Phase 4+)

```mermaid
stateDiagram-v2
    [*] --> CART_OPEN
    CART_OPEN --> PREVIEWED : preview_order (snapshots cart_hash, binds user_id + addr)
    PREVIEWED --> STANDARD_APPROVED : user explicitly approves preview
    STANDARD_APPROVED --> PLACED : place_order (if total <= 2000 INR)
    STANDARD_APPROVED --> HIGH_VALUE_PENDING : total > 2000 INR
    HIGH_VALUE_PENDING --> HIGH_VALUE_APPROVED : separate explicit second user approval
    HIGH_VALUE_APPROVED --> PLACED : place_order (consumes both tokens atomically)
    PREVIEWED --> CART_OPEN : cart mutated / token expired
    STANDARD_APPROVED --> CART_OPEN : cart mutated / token expired
    HIGH_VALUE_PENDING --> CART_OPEN : cart mutated / token expired
    HIGH_VALUE_APPROVED --> CART_OPEN : cart mutated / token expired
```

Mandatory invariants:
- **Cart-hash binding:** SHA-256 of canonical sorted `[(dish_id, quantity, unit_price)]` + `restaurant_id` + server `total` + `delivery_address_id`. Any mutation invalidates prior tokens (`CART_MODIFIED`).
- **User ownership:** Tokens bind `user_id` from bearer token; cross-user redemption fails.
- **Expiry:** Short TTL; expired tokens fail with `CONFIRMATION_EXPIRED`.
- **Single-use consumption:** Atomic consume-on-write on `place_order`; replay returns `CONFIRMATION_ALREADY_USED` (or cached response for matching `idempotency_key`).
- **Idempotency:** Scoped to `(user_id, idempotency_key)`.
- **High-value gate (`> ₹2,000`):** Separate second approval step outside MCP via `GET /api/orders/confirmations/{id}/review` (issues single-use `human_approval_nonce` + full review summary) and `POST /api/orders/high-value-approval` (requires `confirmation_token`, `human_approval_nonce`, `acknowledged_total`, `acknowledged_cart_hash`, and `human_consent=true`). Note: bearer auth alone does **not** independently prove human presence; Phase 5+ UI must bind this to a separate browser session / CSRF / WebAuthn flow.
- **Idempotency fingerprint:** `(user_id, idempotency_key)` is bound to `orders.idempotency_fingerprint` (SHA-256 of user + confirmation/approval token hashes). Matching retries return the original order; reusing a key for a different request returns `CONFLICT`.
- **Quantity cap:** `MAX_QUANTITY_PER_DISH = 25` enforced at both service and MCP levels.

## 5. Order Lifecycle Simulator (Phase 4+)

- Exact lifecycle: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` (plus terminal `CANCELLED`).
- Cancellation is allowed **only** in `PLACED` and `ACCEPTED`; rejected from `PREPARING` onwards (`INVALID_STATE`).
- Persists transition history with UTC timestamps so `track_order` reflects deterministic progression.

## 6. Streaming UI & Evaluation Harness (Later Phases)

- **Streaming UI (SSE):** Real-time streamed assistant responses, tool-status events, explicit confirmation cards (exact `dish_id`, qty, server total, address, caveats, and separate high-value approval control above ₹2,000), and live order tracking view.
- **Evaluation Harness (M6):** Mints per-user bearer tokens via `POST /api/eval/token` and runs Genie end to end against `/mcp` across `intents.json` plus adversarial/regression tests.

## 7. Catalog & Allergen Metadata Policy

- Preserve immutable source files in `data/source/twiggy_genie_v1/` and exact IDs (`R001`–`R120`, `D0001`–`D3000`).
- **Allergen metadata uncertainty:** Source `allergens` arrays reflect catalog-declared tags only (`allergens_source="catalog_declared_unverified"`, `allergens_verified=false`). An empty array (`[]`) means **no allergens listed in catalog metadata** — never independently verified allergen-free. When allergen restrictions apply, filtering fails closed and excludes empty/unknown metadata. Preserve immutable-ID caveats for `Bhel Puri` (64 rows) and `Peanut Chikki` (60 rows).

## 8. Structured Error Contract

```json
{
  "error": {
    "code": "UNAUTHORIZED | FORBIDDEN | VALIDATION_ERROR | NOT_FOUND | NO_SAFE_MATCH | RESTAURANT_CLOSED | RESTAURANT_MISMATCH | DIET_VIOLATION | ALLERGEN_CONFLICT | CONFIRMATION_REQUIRED | HIGH_VALUE_CONFIRMATION_REQUIRED | CONFIRMATION_EXPIRED | CONFIRMATION_ALREADY_USED | CART_MODIFIED | CONFLICT | INVALID_STATE",
    "message": "Human-readable explanation",
    "details": {}
  }
}
```
