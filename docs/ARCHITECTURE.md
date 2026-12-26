# Twiggy Genie Architecture

## Product overview

Twiggy Genie combines:

- A PostgreSQL commerce backend
- A Streamable HTTP MCP server
- A React/TypeScript chat and commerce interface

It supports discovery, carts, immutable previews, browser/WebAuthn approval, tracking/cancellation, order history and streamed Genie conversations.

## System context

```mermaid
flowchart LR
    U["Customer / Evaluator"] --> UI["React Genie UI"]
    U --> MC["MCP Client"]
    UI --> REST["FastAPI REST"]
    UI --> SSE["Streaming SSE"]
    MC -->|"Bearer mcp:commerce"| MCP["Streamable HTTP /mcp"]
    SSE --> Agent["Genie Agent"]
    Agent --> LLM["Groq or deterministic fallback"]
    Agent --> Internal["Server-side MCP client"]
    REST --> Core["Commerce and policy engine"]
    MCP --> Core
    Internal --> Core
    Core --> PG[("PostgreSQL")]
    Core --> Seed["Immutable catalog"]
```

## Technology

- Python 3.12, FastAPI
- SQLAlchemy 2, Alembic, PostgreSQL 16
- MCP Python SDK
- React 19, TypeScript, Vite, Tailwind CSS
- Docker/Docker Compose
- Optional Groq-compatible chat-completions API

## Request flow

1. Interactive users register or log in and receive an HttpOnly browser session plus a scoped MCP bearer token.
2. Evaluators call `POST /api/eval/token` for an `mcp:commerce` bearer token.
3. Cart and commerce operations derive ownership and profile data from authentication.
4. Server-side logic recomputes prices, fees, tax and ETA.
5. `preview_order` creates an immutable snapshot and cart hash.
6. `place_order` atomically consumes matching confirmation and optional high-value approval.
7. Lifecycle transitions persist to order history and tracking.

## Authentication and security

- Evaluation/MCP users receive scoped opaque bearer tokens.
- Interactive browser sessions use HttpOnly cookies and CSRF/Origin controls for human actions.
- Passwords use PBKDF2-HMAC-SHA256 with random salts.
- Orders above ₹2,000 require a browser session and ES256 WebAuthn assertion.
- Cart, address, order and history operations are ownership-scoped.
- MCP tokens cannot mint browser sessions or complete high-value approval.
- Replay, idempotency, cart mutation invalidation and cancellation state are enforced.

## Exact MCP tools

| Tool | Purpose |
| --- | --- |
| `search_restaurants` | Discover filtered/open kitchens |
| `get_menu` | Return menu data under the authenticated profile |
| `add_to_cart` | Add a dish and enforce quantity/diet/allergen rules |
| `view_cart` | Return server-calculated totals and ETA |
| `preview_order` | Snapshot cart/address/total and issue confirmation |
| `place_order` | Atomically place an order from a valid preview |
| `track_order` | Return owned-order lifecycle and ETA |
| `cancel_order` | Cancel owned `PLACED`/`ACCEPTED` orders only |

The MCP endpoint is `/mcp`. Tool schemas remain unchanged.

## Data model

Primary tables include:

- Users, profiles, addresses, access and browser sessions
- Restaurants and immutable dishes
- Carts and cart items
- Order confirmations and high-value approvals
- WebAuthn credentials and challenges
- Orders, immutable order items and order transitions

Historical details use `orders.address_snapshot` and `order_items` snapshots rather than live profile/address/catalog data.

## REST surfaces

REST routers cover authentication/session, profile/address, cart, high-value approval, chat and order history. History endpoints are:

- `GET /api/orders`
- `GET /api/orders/{order_id}`

Both require the interactive browser session and scope all records by authenticated user. History pagination defaults to 20 and caps at 100.

## LLM and streaming

If `GROQ_API_KEY` is set, the agent uses `GroqLLMProvider` with `GROQ_MODEL`. If not set, it uses a deterministic offline planner. Streaming responses expose tool start/result/error events and refresh the live cart.

LLM output can select tools, but server-side validation remains authoritative.

## M6 evaluation harness

`scripts/evaluate_m6.py` executes the source intent corpus through the real `/api/chat/stream` workflow and executes direct real-MCP security scenarios for guardrails not fully represented by the sample intent corpus. It creates isolated evaluation users, uses server-calculated carts and confirmations, and optionally removes evaluation-owned database users after the run.

The harness emits a Markdown report and machine-readable JSON. Provider cost is marked unavailable when usage data is not exposed; it is never substituted with an estimate or zero.

M6.1 distinguishes PASS, FAIL and NOT_VERIFIABLE. Task latency, MCP call counting, cleanup ownership and direct-scenario isolation are documented in the report.

## Deployment shape

The root Dockerfile builds React and serves the bundle with FastAPI in one non-root image. Docker Compose includes PostgreSQL and application services.

Production configuration requires:

- `DATABASE_URL` and managed PostgreSQL credentials
- `INTERNAL_MCP_URL`
- `APP_ENV=production`
- `COOKIE_SECURE=true`
- HTTPS `BROWSER_ALLOWED_ORIGINS`
- `WEBAUTHN_RP_ID` and HTTPS `WEBAUTHN_ALLOWED_ORIGINS`
- `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS`
- Optional `GROQ_API_KEY` and `GROQ_MODEL`

No secret values belong in source code or the browser.

## Limitations

- Billing is simulated.
- Groq is optional and has no provider quota bundled with the repository.
- Real rider GPS, delivery proof and payment gateways are not implemented.
- A public host, PostgreSQL service and HTTPS domain remain deployment prerequisites.
