"""SSE streaming chat endpoint wired to the real MCP Streamable HTTP server + user-scoped persistence."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agent import stream_genie_turn
from app.auth import AuthContext, bearer_scheme, get_current_auth, utc_now
from app.browser_auth import BrowserAuthContext, get_browser_auth, get_browser_auth_with_csrf
from app.config import settings
from app.db import SessionLocal, get_db
from app.llm import get_llm_provider
from app.models import ChatConversation, ChatMessageRecord
from app.rate_limit import check_rate_limit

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


def _get_or_create_latest_conversation(db: Session, user_id: UUID) -> ChatConversation:
    conv = db.scalar(
        select(ChatConversation)
        .options(joinedload(ChatConversation.messages))
        .where(ChatConversation.user_id == user_id)
        .order_by(ChatConversation.updated_at.desc(), ChatConversation.created_at.desc())
        .limit(1)
    )
    if conv is None:
        conv = ChatConversation(user_id=user_id)
        db.add(conv)
        db.flush()
    return conv


@router.get("/conversations/latest")
def get_latest_conversation(
    auth: BrowserAuthContext = Depends(get_browser_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return the authenticated user's latest Genie conversation (never exposes tokens/secrets)."""
    conv = db.scalar(
        select(ChatConversation)
        .options(joinedload(ChatConversation.messages))
        .where(ChatConversation.user_id == auth.user_id)
        .order_by(ChatConversation.updated_at.desc(), ChatConversation.created_at.desc())
        .limit(1)
    )
    if conv is None:
        return {"conversation_id": None, "messages": []}
    return {
        "conversation_id": str(conv.id),
        "messages": [
            {
                "id": str(m.id),
                "role": m.role,
                "text": m.text,
                "tools": list(m.tools_json or []),
            }
            for m in conv.messages
        ],
    }


@router.post("/conversations/reset")
def reset_conversation(
    auth: BrowserAuthContext = Depends(get_browser_auth_with_csrf),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Start a fresh persisted Genie conversation for the authenticated user."""
    check_rate_limit(f"chat_reset:{auth.user_id}", limit=30, window_seconds=60)
    conv = ChatConversation(user_id=auth.user_id)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {"conversation_id": str(conv.id), "messages": []}


@router.post("/stream")
async def chat_stream(
    request: Request,
    payload: ChatStreamRequest,
    _auth: AuthContext = Depends(get_current_auth),
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> StreamingResponse:
    """Stream Genie responses and visible MCP tool events via SSE, persisting sanitized turns."""
    check_rate_limit(f"chat:{_auth.user_id}", limit=30, window_seconds=60)
    mcp_url = settings.effective_internal_mcp_url()
    bearer_token = credentials.credentials.strip()
    user_id = _auth.user_id

    # Persist user message before streaming
    with SessionLocal() as db:
        conv = _get_or_create_latest_conversation(db, user_id)
        conv_id = conv.id
        db.add(
            ChatMessageRecord(
                conversation_id=conv_id,
                role="user",
                text=payload.message,
                tools_json=[],
            )
        )
        conv.updated_at = utc_now()
        db.commit()

    raw_gen = stream_genie_turn(
        mcp_url=mcp_url,
        bearer_token=bearer_token,
        user_message=payload.message,
        history=[h.model_dump() for h in payload.history],
        llm_provider=get_llm_provider(),
        confirm_order=payload.confirm_order,
        confirmation_token=payload.confirmation_token,
        idempotency_key=payload.idempotency_key,
        high_value_approval_token=payload.high_value_approval_token,
        profile_allergens=list(_auth.profile.allergens),
        profile_diet=_auth.profile.diet,
        profile_budget=_auth.profile.budget,
    )

    async def persisting_stream():
        assistant_chunks: list[str] = []
        sanitized_tools: list[dict[str, Any]] = []
        try:
            async for chunk in raw_gen:
                yield chunk
                # Parse SSE chunk to capture sanitized text & tool traces only (never tokens/secrets)
                event_type = ""
                data_raw = ""
                for line in chunk.split("\n"):
                    if line.startswith("event:"):
                        event_type = line[6:].strip()
                    elif line.startswith("data:"):
                        data_raw += line[5:].strip()
                if not data_raw:
                    continue
                try:
                    ev_payload = json.loads(data_raw)
                except Exception:
                    continue
                if event_type == "token" and isinstance(ev_payload.get("text"), str):
                    assistant_chunks.append(ev_payload["text"])
                elif event_type == "tool_start":
                    sanitized_tools.append(
                        {
                            "tool": str(ev_payload.get("tool", "")),
                            "phase": "start",
                            "summary": "called",
                        }
                    )
                elif event_type == "tool_result":
                    sanitized_tools.append(
                        {
                            "tool": str(ev_payload.get("tool", "")),
                            "phase": "result",
                            "isError": bool(ev_payload.get("is_error", False)),
                            "summary": str(ev_payload.get("summary", "done")),
                        }
                    )
        finally:
            final_text = "".join(assistant_chunks).strip()
            if final_text or sanitized_tools:
                with SessionLocal() as db:
                    conv_row = db.get(ChatConversation, conv_id)
                    if conv_row is not None:
                        db.add(
                            ChatMessageRecord(
                                conversation_id=conv_id,
                                role="assistant",
                                text=final_text or "Completed.",
                                tools_json=sanitized_tools,
                            )
                        )
                        conv_row.updated_at = utc_now()
                        db.commit()

    return StreamingResponse(
        persisting_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
