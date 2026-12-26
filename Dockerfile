# Stage 1: Build React + Vite + TypeScript frontend
FROM node:22-alpine AS frontend-builder

WORKDIR /frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/public ./public
COPY frontend/src ./src

RUN npm run build

# Stage 2: Minimal Python 3.12 backend serving API, /mcp, SSE, and static frontend/dist
FROM python:3.12-slim AS runtime

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_SOURCE_DIR=/app/data/source/twiggy_genie_v1 \
    FRONTEND_DIST_DIR=/app/frontend_dist \
    PORT=8000

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/alembic.ini ./alembic.ini
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY backend/start.sh ./start.sh
COPY data/source/twiggy_genie_v1 /app/data/source/twiggy_genie_v1
COPY --from=frontend-builder /frontend/dist /app/frontend_dist

RUN sed -i 's/\r$//' /app/start.sh \
    && chmod 0755 /app/start.sh \
    && adduser --disabled-password --gecos "" --uid 10001 appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

CMD ["/app/start.sh"]
