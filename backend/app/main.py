"""Twiggy Genie FastAPI entrypoint (health, auth/eval token, profile/addresses, and /mcp)."""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import SessionLocal, get_db
from app.mcp_server import MCPBearerAuthMiddleware, create_mcp_server
from app.routers import auth, chat, orders, profile, session, webauthn


def create_app(
    *,
    db_session_factory: Callable[[], Session] = SessionLocal,
    allowed_hosts: list[str] | None = None,
    allowed_origins: list[str] | None = None,
) -> FastAPI:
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

    application = FastAPI(title="Twiggy Genie API", version="0.5.0", lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5180", "http://127.0.0.1:5180"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(auth.router)
    application.include_router(session.router)
    application.include_router(webauthn.router)
    application.include_router(profile.router)
    application.include_router(orders.router)
    application.include_router(chat.router)

    @application.get("/health")
    def health(db: Session = Depends(get_db)) -> dict[str, str]:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}

    # Mount remote Streamable HTTP MCP server (exposes authenticated POST/GET/DELETE /mcp).
    application.mount("/", mcp_app)
    return application


app = create_app()
