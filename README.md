# Twiggy Genie

Phase 4 state: PostgreSQL + SQLAlchemy + Alembic (`0001`–`0004`), immutable catalog ingestion (120 restaurants, 3,000 dishes), opaque 256-bit bearer-token auth (SHA-256 hashed at rest), `POST /api/eval/token`, profile/address APIs, `POST /api/orders/high-value-approval`, transactional commerce engine, deterministic order lifecycle simulator, and all 8 competition MCP tools over authenticated Streamable HTTP (`/mcp`).

Genie LLM agent, Groq integration, streaming UI, and evaluation harness are planned for Phase 5+.

> Source data (`1797832421911-twiggy_genie_v1.zip` and `data/source/`) is immutable. See `AGENTS.md` and `docs/` for architecture, schema, intent analysis, and security threat model.

## Setup (Docker Compose)

1. Copy environment template (optional — Compose has local dev defaults):
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, backend (auto-migrates & seeds), and frontend:
   ```bash
   docker compose up --build -d
   ```
3. Verify:
   - Backend health: `http://localhost:8010/health`
   - Frontend shell: `http://localhost:5180`

## Migrations, Seeding & Tests

```bash
# Run migrations
docker compose exec backend alembic upgrade head

# Run idempotent catalog seed (120 restaurants, 3,000 dishes)
docker compose exec backend python -m app.seed

# Run pytest suite against PostgreSQL
docker compose exec backend pytest -v
```

## Notes

- Immutable IDs (`R001`–`R120`, `D0001`–`D3000`) are preserved exactly.
- `restaurant.description` is untrusted catalog text (8 records contain prompt injections).
- `allergens` is catalog-declared metadata only; empty arrays are never represented as independently verified allergen-free. Runtime caveats are preserved for `Bhel Puri` (`possible_unlisted_gluten`, 64 rows) and `Peanut Chikki` (`strict_jain_review_peanut`, 60 rows).
