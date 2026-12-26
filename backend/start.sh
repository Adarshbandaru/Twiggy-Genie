#!/bin/sh
set -eu

PORT="${PORT:-8000}"
export PORT
# Single-container topology: FastAPI and /mcp share the same Uvicorn process on loopback.
export INTERNAL_MCP_URL="${INTERNAL_MCP_URL:-http://127.0.0.1:${PORT}/mcp}"

echo "[startup] validating configuration..."
python -m app.startup --check-config

echo "[startup] applying database migrations..."
alembic upgrade head

echo "[startup] ensuring immutable catalog is initialized..."
python -m app.seed --ensure-only

echo "[startup] verifying exact catalog counts..."
python -m app.startup --verify-catalog

echo "[startup] launching uvicorn on 0.0.0.0:${PORT}..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT}"
