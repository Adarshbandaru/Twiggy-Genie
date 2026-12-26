"""Interactive browser session + Origin + CSRF authentication for human-approval endpoints.

Strictly separate from MCP bearer tokens:
- Requests presenting ONLY an Authorization: Bearer token are rejected (403 HUMAN_SESSION_REQUIRED).
- State-changing requests require a valid HttpOnly SameSite=Strict cookie, an allowed Origin header,
  and a matching X-CSRF-Token header.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta, timezone
import hmac
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auth import generate_opaque_token, hash_token, utc_now
from app.config import settings
from app.db import get_db
from app.models import BrowserSession, User, UserProfile

SESSION_COOKIE_NAME = "tg_session"
CSRF_HEADER_NAME = "x-csrf-token"


@dataclass(frozen=True)
class BrowserAuthContext:
    user_id: UUID
    session_id: UUID
    profile: UserProfile


def issue_browser_session(
    db: Session,
    user_id: UUID,
    *,
    ttl_hours: int | None = None,
) -> tuple[str, str, BrowserSession]:
    """Create a browser session storing ONLY SHA-256 hashes of session & CSRF tokens."""
    hours = settings.token_ttl_hours if ttl_hours is None else ttl_hours
    session_token = generate_opaque_token()
    csrf_token = generate_opaque_token()
    now = utc_now()
    row = BrowserSession(
        user_id=user_id,
        session_token_hash=hash_token(session_token),
        csrf_token_hash=hash_token(csrf_token),
        created_at=now,
        expires_at=now + timedelta(hours=hours),
    )
    db.add(row)
    db.flush()
    return session_token, csrf_token, row


def _forbidden(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"error": {"code": code, "message": message, "details": {}}},
    )


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin", "").strip()
    allowed = set(settings.parsed_browser_allowed_origins())
    if not origin or origin not in allowed:
        raise _forbidden("ORIGIN_FORBIDDEN", "Missing or disallowed Origin header")


def _load_valid_browser_session(request: Request, db: Session) -> tuple[BrowserSession, UserProfile]:
    raw_session = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_session or not raw_session.strip():
        raise _forbidden(
            "HUMAN_SESSION_REQUIRED",
            "Interactive browser session cookie is required; MCP bearer tokens are not accepted",
        )

    digest = hash_token(raw_session.strip())
    stmt = (
        select(BrowserSession)
        .options(joinedload(BrowserSession.user).joinedload(User.profile))
        .where(BrowserSession.session_token_hash == digest)
    )
    row = db.scalar(stmt)
    if row is None:
        raise _forbidden("HUMAN_SESSION_REQUIRED", "Invalid browser session")
    if row.revoked_at is not None:
        raise _forbidden("HUMAN_SESSION_REQUIRED", "Browser session has been revoked")

    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= utc_now():
        raise _forbidden("HUMAN_SESSION_REQUIRED", "Browser session has expired")

    if row.user is None or row.user.profile is None:
        raise _forbidden("HUMAN_SESSION_REQUIRED", "Authenticated browser user profile not found")

    return row, row.user.profile


def get_browser_auth(
    request: Request,
    db: Session = Depends(get_db),
) -> BrowserAuthContext:
    """Authenticate safe (read-only) requests via interactive browser session cookie."""
    row, profile = _load_valid_browser_session(request, db)
    return BrowserAuthContext(user_id=row.user_id, session_id=row.id, profile=profile)


def get_optional_browser_auth(
    request: Request,
    db: Session = Depends(get_db),
) -> BrowserAuthContext | None:
    """Return BrowserAuthContext if a valid browser session cookie is present, else None (guest)."""
    if not request.cookies.get(SESSION_COOKIE_NAME):
        return None
    try:
        row, profile = _load_valid_browser_session(request, db)
        return BrowserAuthContext(user_id=row.user_id, session_id=row.id, profile=profile)
    except HTTPException:
        return None


def get_browser_auth_with_csrf(
    request: Request,
    db: Session = Depends(get_db),
) -> BrowserAuthContext:
    """Authenticate state-changing human-approval requests via session cookie + Origin + X-CSRF-Token."""
    _check_origin(request)
    row, profile = _load_valid_browser_session(request, db)
    csrf_header = request.headers.get(CSRF_HEADER_NAME, "").strip()
    if not csrf_header:
        raise _forbidden("CSRF_INVALID", "Missing X-CSRF-Token header")

    provided_hash = hash_token(csrf_header)
    if not hmac.compare_digest(provided_hash, row.csrf_token_hash):
        raise _forbidden("CSRF_INVALID", "Invalid X-CSRF-Token header")

    return BrowserAuthContext(user_id=row.user_id, session_id=row.id, profile=profile)
