"""SSE streaming chat endpoint wired to the real MCP Streamable HTTP server."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from app.agent import stream_genie_turn
from app.auth import AuthContext, get_current_auth
from app.config import settings
from app.db import get_db
from app.llm import get_llm_provider
from app.rate_limit import check_rate_limit
from fastapi.security import HTTPAuthorizationCredentials
from app.auth import bearer_scheme

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatMessage(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    role: str
    content: str


class ChatStreamRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list)
    confirm_order: bool = False
    confirmation_token: str | None = None
    idempotency_key: str | None = None
    high_value_approval_token: str | None = None


@router.post("/stream")
async def chat_stream(
    request: Request,
    payload: ChatStreamRequest,
    _auth: AuthContext = Depends(get_current_auth),
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> StreamingResponse:
    """Stream Genie responses and visible MCP tool events via SSE.

    Rate-limited once per HTTP request (never per emitted SSE event).
    """
    check_rate_limit(f"chat:{_auth.user_id}", limit=30, window_seconds=60)
    mcp_url = settings.internal_mcp_url
    bearer_token = credentials.credentials.strip()

    event_gen = stream_genie_turn(
        mcp_url=mcp_url,
        bearer_token=bearer_token,
        user_message=payload.message,
        history=[h.model_dump() for h in payload.history],
        llm_provider=get_llm_provider(),
        confirm_order=payload.confirm_order,
        confirmation_token=payload.confirmation_token,
        idempotency_key=payload.idempotency_key,
        high_value_approval_token=payload.high_value_approval_token,
    )
    return StreamingResponse(
        event_gen,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
