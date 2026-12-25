"""Opaque 256-bit bearer token issuance and FastAPI authentication dependency."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.db import get_db
from app.models import AccessToken, User, UserProfile

bearer_scheme = HTTPBearer(auto_error=False)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_opaque_token() -> str:
    """Generate a cryptographically random 256-bit opaque bearer token."""
    return secrets.token_urlsafe(32)


def hash_token(plaintext_token: str) -> str:
    """Compute SHA-256 hex digest of a bearer token for storage and lookup."""
    return hashlib.sha256(plaintext_token.encode("utf-8")).hexdigest()


TOKEN_SCOPES = frozenset({"mcp:commerce", "user:interactive"})
PBKDF2_ITERATIONS = 600_000


def hash_password(password: str) -> str:
    """Hash a user password using PBKDF2-HMAC-SHA256 with a random 128-bit salt."""
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification of a PBKDF2-HMAC-SHA256 password hash."""
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iters = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
    return secrets.compare_digest(actual, expected)


def issue_access_token(
    db: Session,
    user_id: UUID,
    *,
    ttl_hours: int | None = None,
    scope: str = "mcp:commerce",
) -> tuple[str, AccessToken]:
    """Create and stage an AccessToken storing ONLY its SHA-256 hash.

    Caller owns transaction commit/rollback. Plaintext token is never logged or persisted.
    """
    if scope not in TOKEN_SCOPES:
        raise ValueError(f"Unsupported token scope: {scope!r}")
    hours = settings.token_ttl_hours if ttl_hours is None else ttl_hours
    if hours <= 0:
        raise ValueError("Token TTL hours must be positive")

    plaintext = generate_opaque_token()
    now = utc_now()
    token_row = AccessToken(
        user_id=user_id,
        token_hash=hash_token(plaintext),
        scope=scope,
        created_at=now,
        expires_at=now + timedelta(hours=hours),
    )
    db.add(token_row)
    db.flush()
    return plaintext, token_row


@dataclass(frozen=True)
class AuthContext:
    user_id: UUID
    token_id: UUID
    scope: str
    profile: UserProfile


def _unauthorized(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"error": {"code": code, "message": message, "details": {}}},
        headers={"WWW-Authenticate": "Bearer"},
    )


class AuthError(Exception):
    """Domain authentication failure raised by shared bearer-token verification."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def authenticate_bearer_token(raw_token: str, db: Session) -> AuthContext:
    """Verify an opaque bearer token against SHA-256 hashes stored in PostgreSQL."""
    cleaned = raw_token.strip()
    if not cleaned:
        raise AuthError("UNAUTHORIZED", "Empty bearer token")

    digest = hash_token(cleaned)
    stmt = (
        select(AccessToken)
        .options(joinedload(AccessToken.user).joinedload(User.profile))
        .where(AccessToken.token_hash == digest)
    )
    token_row = db.scalar(stmt)
    if token_row is None:
        raise AuthError("UNAUTHORIZED", "Invalid bearer token")
    if token_row.revoked_at is not None:
        raise AuthError("UNAUTHORIZED", "Bearer token has been revoked")

    now = utc_now()
    expires_at = token_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise AuthError("UNAUTHORIZED", "Bearer token has expired")

    if token_row.user is None or token_row.user.profile is None:
        raise AuthError("UNAUTHORIZED", "Authenticated user profile not found")

    return AuthContext(
        user_id=token_row.user_id,
        token_id=token_row.id,
        scope=token_row.scope,
        profile=token_row.user.profile,
    )


def get_current_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    """Authenticate request strictly from the presented bearer token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("UNAUTHORIZED", "Missing bearer token")

    try:
        return authenticate_bearer_token(credentials.credentials, db)
    except AuthError as exc:
        raise _unauthorized(exc.code, exc.message) from exc
