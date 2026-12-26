"""Twiggy Genie FastAPI entrypoint (health, auth/eval token, profile/addresses, /mcp, and optional SPA dist)."""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
import json
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import settings
from app.db import SessionLocal, get_db
from app.mcp_server import MCPBearerAuthMiddleware, create_mcp_server, is_mcp_path
from app.routers import auth, cart, catalog, chat, orders, profile, session, webauthn

# Careful CSP matching the built React/Vite SPA, Google Fonts, and inline SVG favicon.
# script-src stays strictly 'self' (no unsafe-inline / unsafe-eval).
_CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)


class _SecurityHeadersMiddleware:
    """Pure ASGI middleware adding baseline security headers without buffering SSE streams."""

    def __init__(self, app: ASGIApp, *, enable_hsts: bool) -> None:
        self._app = app
        self._base_headers: list[tuple[bytes, bytes]] = [
            (b"x-content-type-options", b"nosniff"),
            (b"x-frame-options", b"DENY"),
            (b"referrer-policy", b"strict-origin-when-cross-origin"),
            (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
            (b"content-security-policy", _CONTENT_SECURITY_POLICY.encode("latin-1")),
        ]
        if enable_hsts:
            # Deliberately omit includeSubDomains until all subdomains are verified HTTPS-ready.
            self._base_headers.append((b"strict-transport-security", b"max-age=31536000"))

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                existing = {name.lower() for name, _ in headers}
                for name, value in self._base_headers:
                    if name not in existing:
                        headers.append((name, value))
                message = {**message, "headers": headers}
            await send(message)

        await self._app(scope, receive, send_with_headers)


async def _send_not_found(send: Send) -> None:
    body = json.dumps(
        {"detail": "Not Found"},
        ensure_ascii=False,
    ).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": 404,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


def _is_reserved_non_spa_path(path: str) -> bool:
    """Paths that must never fall back to SPA index.html."""
    if path == "/api" or path.startswith("/api/"):
        return True
    if path == "/health" or path.startswith("/health/"):
        return True
    if path in ("/docs", "/redoc", "/openapi.json") or path.startswith("/docs/"):
        return True
    # Any /mcp* path (including /mcp-evil) must never serve SPA HTML.
    if path.startswith("/mcp"):
        return True
    return False


class _McpAndSpaFallbackASGI:
    """Dispatches /mcp (and /mcp/*) to authenticated MCP app, and optionally serves frontend/dist."""

    def __init__(self, mcp_app: ASGIApp, frontend_dist_dir: Path | None) -> None:
        self._mcp_app = mcp_app
        self._dist_root: Path | None = None
        if frontend_dist_dir is not None:
            resolved = frontend_dist_dir.resolve()
            if (resolved / "index.html").is_file():
                self._dist_root = resolved

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._mcp_app(scope, receive, send)
            return

        path = scope.get("path", "")
        if is_mcp_path(path):
            await self._mcp_app(scope, receive, send)
            return

        method = scope.get("method", "GET").upper()
        if method not in ("GET", "HEAD") or _is_reserved_non_spa_path(path):
            await _send_not_found(send)
            return

        if self._dist_root is None:
            await _send_not_found(send)
            return

        rel = path.lstrip("/")
        if rel:
            candidate = (self._dist_root / rel).resolve()
            if not candidate.is_relative_to(self._dist_root):
                await _send_not_found(send)
                return
            if candidate.is_file():
                response = FileResponse(candidate)
                await response(scope, receive, send)
                return
            # Do not serve index.html for missing static assets (e.g., /assets/missing.js).
            if "." in Path(rel).name:
                await _send_not_found(send)
                return

        index_resp = FileResponse(self._dist_root / "index.html")
        await index_resp(scope, receive, send)


def create_app(
    *,
    db_session_factory: Callable[[], Session] = SessionLocal,
    allowed_hosts: list[str] | None = None,
    allowed_origins: list[str] | None = None,
    frontend_dist_dir: Path | None = None,
    app_env: str | None = None,
) -> FastAPI:
    effective_env = (app_env if app_env is not None else settings.app_env).lower()
    is_prod = effective_env == "production"

    mcp_srv = create_mcp_server(
        db_session_factory=db_session_factory,
        allowed_hosts=allowed_hosts,
        allowed_origins=allowed_origins,
    )
    mcp_app = MCPBearerAuthMiddleware(
        mcp_srv.streamable_http_app(),
        db_session_factory=db_session_factory,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with mcp_srv.session_manager.run():
            yield

    cors_origins = (
        allowed_origins
        if allowed_origins is not None
        else settings.parsed_browser_allowed_origins()
    )
    dist_dir = frontend_dist_dir if frontend_dist_dir is not None else settings.frontend_dist_dir

    application = FastAPI(
        title="Twiggy Genie API",
        version="0.5.0",
        lifespan=lifespan,
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Outermost middleware so headers apply uniformly to 2xx, 4xx, 5xx, SSE, and /mcp responses.
    application.add_middleware(_SecurityHeadersMiddleware, enable_hsts=is_prod)

    application.include_router(auth.router)
    application.include_router(session.router)
    application.include_router(webauthn.router)
    application.include_router(profile.router)
    application.include_router(catalog.router)
    application.include_router(cart.router)
    application.include_router(orders.router)
    application.include_router(chat.router)

    @application.get("/health")
    def health(db: Session = Depends(get_db)) -> dict[str, str]:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}

    # Mount fallback dispatcher at "/":
    # - /mcp and /mcp/* -> MCPBearerAuthMiddleware -> FastMCP Streamable HTTP
    # - /api/*, /health/*, /mcp-evil, mutating unknowns -> 404 JSON
    # - GET/HEAD static files & SPA routes -> frontend/dist (no MCP bearer auth required)
    application.mount("/", _McpAndSpaFallbackASGI(mcp_app, dist_dir))
    return application


app = create_app()