# Twiggy Genie

Twiggy Genie is an authenticated food-commerce application with a PostgreSQL backend, a remote Streamable HTTP MCP server, and a React/TypeScript Genie interface. It supports catalog discovery, dietary and allergen guardrails, carts, immutable previews, interactive high-value approval, tracking/cancellation, order history, and streaming chat.

No public deployment URL is claimed until it has been verified.

## Major features

- Registration, login, browser sessions, CSRF protection, passkeys and profile/address management
- Restaurant and dish catalog for Bengaluru, Mumbai, Delhi, Hyderabad, Pune and Chennai
- Diet and catalog-declared allergen filtering with honest caveats
- Server-calculated carts, previews, fees, tax, ETA, idempotency and immutable order snapshots
- Separate browser/WebAuthn approval for orders above ₹2,000
- Active, delivered and cancelled order history
- Streaming Genie chat with visible MCP tool phases
- Warm ivory, espresso, terracotta and antique-gold light/dark design

## Technology stack

- Python 3.12, FastAPI
- SQLAlchemy 2, Alembic, PostgreSQL 16
- MCP Python SDK, Streamable HTTP
- React 19, TypeScript, Vite 6, Tailwind CSS 4
- PBKDF2-HMAC-SHA256, opaque bearer tokens, HttpOnly cookies, CSRF and ES256 WebAuthn
- Optional Groq OpenAI-compatible chat-completions API
- Docker and Docker Compose

## Quick start

```bash
cp .env.example .env
docker compose up --build -d
```

- Frontend: `http://localhost:5180`
- Backend health: `http://localhost:8010/health`
- MCP endpoint: `http://localhost:8010/mcp`

Stop the stack:

```bash
docker compose down
```

## Database migration and seed

Migrations and seeding run during backend startup. Run them explicitly with:

```bash
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.seed
```

The seed preserves immutable restaurant IDs `R001`–`R120` and dish IDs `D0001`–`D3000`.

## MCP connectivity

The MCP endpoint is `POST /mcp` (Streamable HTTP). Authenticate with the scoped bearer token returned by `POST /api/eval/token` or interactive login:

```http
Authorization: Bearer <token>
Content-Type: application/json
```

The exact exposed tools are:

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

MCP bearer tokens cannot mint browser sessions or complete separate human approval.

## Evaluator and demo instructions

Create an account through the UI's Create account flow. It creates a scoped browser-session plus MCP experience without publishing demo passwords.

For API evaluation:

1. Call `POST /api/eval/token` with a supported city, diet, allergen list and optional budget.
2. Use the returned token for `/mcp`.
3. Search, open menus, add items, preview and place standard orders.
4. Track and cancel orders while their status remains cancellable.

For browser history and high-value journeys:

- Register or log in, save a delivery address and place an order.
- Open **Orders** for history and details.
- Orders above ₹2,000 require passkey enrollment and browser/WebAuthn approval.

No real credentials are published. Evaluators should create their own account or mint a fresh evaluation token.

## Tests

Backend:

```bash
cd backend
python -m pytest -q
```

Frontend:

```bash
cd frontend
node --test tests/*.test.mjs
npm run build
```

Verified in the implementation environment:

- Backend suite: 67 passed before the latest focused fixture addition.
- Focused order-history fixtures: 2 passed.
- Frontend suite: 25 passed.
- Frontend production build: passed.

Rerun these commands before release and report the actual result.

## M6 evaluation harness

Run the 40 source intents plus focused real-MCP adversarial scenarios:

```bash
python scripts/evaluate_m6.py \
  --base-url http://localhost:8010 \
  --mcp-url http://localhost:8010/mcp
```

Set `DATABASE_URL` to enable expired-confirmation, cross-user and evaluation-owned cleanup fixtures. The harness writes:

- `docs/M6_EVALUATION_REPORT.md`
- `docs/M6_EVALUATION_RESULTS.json`

It uses real `/api/chat/stream` and `/mcp` calls. It does not place real-world orders or call payment services. Cost is reported only when a provider exposes usage data; unavailable provider cost is never represented as zero.

M6.1 evidence run: 53 tasks — 19 PASS, 12 FAIL, 22 NOT_VERIFIABLE, 0 constraint violations. Average MCP tool calls/task: 1.17. Average latency: 720.18 ms. Provider: deterministic fallback; cost unavailable. Cleanup status: PASS.

## Security and data policy

- Identity and ownership are derived server-side from authentication.
- Historical details reuse immutable order/address/item snapshots.
- Confirmation and approval tokens are not exposed by order-history APIs.
- Catalog descriptions are untrusted. Allergen arrays are catalog-declared metadata only.
- `Bhel Puri` and `Peanut Chikki` caveats are preserved.
- Billing is simulated; no real payment gateway or refunds are implemented.

## AI usage disclosure

Genie uses a provider-independent LLM protocol. When `GROQ_API_KEY` is configured, `GroqLLMProvider` calls Groq with `GROQ_MODEL`. When no key is configured, Genie uses the deterministic offline fallback/planner and makes no external model call.

The LLM interprets requests and proposes tool calls. Server-side policy always revalidates ownership, profile, address, diet, allergens, cart totals, confirmation state and high-value approval.

## Limitations

- No public deployment URL is verified.
- Live Groq behavior requires an operator-provided key and provider quota.
- Payment processing is simulated.
- Session/MCP bearer state remains intentionally in-memory in the browser.
- Real vendor/admin/rider workflows are outside scope.
