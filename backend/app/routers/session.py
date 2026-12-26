"""Interactive browser-session and account authentication endpoints.

Security invariants:
- MCP/eval tokens (scope='mcp:commerce') MUST NEVER mint browser sessions (403 SCOPE_FORBIDDEN).
- Interactive accounts authenticate via PBKDF2-HMAC-SHA256 password credentials.
- Cookies use HttpOnly, SameSite=Strict, and env-driven Secure flag (default True in production).
- Rate limiting protects login endpoints.
"""

from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.auth import (
    AuthContext,
    get_current_auth,
    hash_password,
    issue_access_token,
    utc_now,
    verify_password,
)
from app.browser_auth import (
    BrowserAuthContext,
    SESSION_COOKIE_NAME,
    get_browser_auth,
    get_browser_auth_with_csrf,
    issue_browser_session,
)
from app.config import settings
from app.db import get_db
from app.models import AccessToken, BrowserSession, User, UserProfile
from app.rate_limit import check_rate_limit
from app.schemas import ALLOWED_ALLERGENS, ALLOWED_CITIES, POSTGRES_INT_MAX, ProfileResponse

router = APIRouter(tags=["session"])


class InteractiveRegisterRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=12, max_length=200)
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int | None = Field(default=None, gt=0, le=POSTGRES_INT_MAX)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        norm = value.strip().lower()
        if "@" not in norm or "." not in norm.split("@")[-1]:
            raise ValueError("Invalid email address")
        return norm

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("Duplicate allergens are not allowed")
        unknown = set(values) - ALLOWED_ALLERGENS
        if unknown:
            raise ValueError(f"Unknown allergen(s): {sorted(unknown)}")
        return values

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        if value not in ALLOWED_CITIES:
            raise ValueError(f"Unsupported city: {value}")
        return value


class InteractiveLoginRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=200)


def _set_session_cookie(response: Response, session_token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        httponly=True,
        samesite="strict",
        secure=settings.effective_cookie_secure(),
        max_age=settings.token_ttl_hours * 3600,
        path="/",
    )


def _check_login_origin(request: Request) -> None:
    origin = request.headers.get("origin", "").strip()
    if origin and origin not in set(settings.parsed_browser_allowed_origins()):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "ORIGIN_FORBIDDEN", "message": "Disallowed Origin header", "details": {}}},
        )


@router.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register_interactive_user(
    request: Request,
    payload: InteractiveRegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Create an interactive user account with password hash, browser session, and scoped MCP token."""
    _check_login_origin(request)
    client_host = request.client.host if request.client else "unknown"
    check_rate_limit(f"register:{client_host}", limit=10, window_seconds=60)

    if db.scalar(select(User.id).where(User.email == payload.email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "CONFLICT", "message": "Email already registered", "details": {}}},
        )

    user = User(is_eval=False, email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        diet=payload.diet,
        allergens=list(payload.allergens),
        city=payload.city,
        budget=payload.budget,
    )
    db.add(profile)
    db.flush()

    session_token, csrf_token, session_row = issue_browser_session(db, user.id)
    # Least-privilege MCP token issued separately for agent/MCP calls (cannot mint browser sessions).
    mcp_token, _ = issue_access_token(db, user.id, scope="mcp:commerce")
    db.commit()

    _set_session_cookie(response, session_token)
    return {
        "session_id": str(session_row.id),
        "user_id": str(user.id),
        "csrf_token": csrf_token,
        "mcp_token": mcp_token,
        "profile": ProfileResponse.model_validate(profile).model_dump(mode="json"),
    }


@router.post("/api/auth/login-browser")
def login_interactive_browser(
    request: Request,
    payload: InteractiveLoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Authenticate an interactive user by email + password and issue a fresh browser session."""
    _check_login_origin(request)
    client_host = request.client.host if request.client else "unknown"
    email = payload.email.strip().lower()
    check_rate_limit(f"login:{client_host}:{email}", limit=10, window_seconds=60)

    user = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.email == email)
    )
    if user is None or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "UNAUTHORIZED", "message": "Invalid email or password", "details": {}}},
        )
    if user.profile is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "FORBIDDEN", "message": "Account profile not found", "details": {}}},
        )

    session_token, csrf_token, session_row = issue_browser_session(db, user.id)
    # Issue a least-privilege MCP bearer token for chat/MCP calls (cannot mint browser sessions).
    mcp_token, _ = issue_access_token(db, user.id, scope="mcp:commerce")
    db.commit()

    _set_session_cookie(response, session_token)
    return {
        "session_id": str(session_row.id),
        "user_id": str(user.id),
        "csrf_token": csrf_token,
        "mcp_token": mcp_token,
        "profile": ProfileResponse.model_validate(user.profile).model_dump(mode="json"),
    }


@router.post("/api/session/login")
def login_browser_session(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Exchange ONLY a 'user:interactive' scoped token for a browser session.

    MCP/evaluation bearer tokens (scope='mcp:commerce') are strictly rejected with 403.
    """
    _check_login_origin(request)
    client_host = request.client.host if request.client else "unknown"
    check_rate_limit(f"session_login:{client_host}", limit=20, window_seconds=60)

    if auth.scope != "user:interactive":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "SCOPE_FORBIDDEN",
                    "message": "MCP/evaluation bearer tokens cannot create interactive browser sessions",
                    "details": {},
                }
            },
        )

    session_token, csrf_token, session_row = issue_browser_session(db, auth.user_id)
    db.commit()

    _set_session_cookie(response, session_token)
    return {
        "session_id": str(session_row.id),
        "user_id": str(auth.user_id),
        "csrf_token": csrf_token,
        "profile": ProfileResponse.model_validate(auth.profile).model_dump(mode="json"),
    }


@router.post("/api/session/rotate")
def rotate_browser_session(
    response: Response,
    browser_auth: BrowserAuthContext = Depends(get_browser_auth_with_csrf),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Rotate session & CSRF tokens atomically, revoking the prior session (prevents fixation)."""
    old = db.get(BrowserSession, browser_auth.session_id)
    if old is not None:
        old.revoked_at = utc_now()
    new_session_token, new_csrf_token, new_row = issue_browser_session(db, browser_auth.user_id)
    db.commit()

    _set_session_cookie(response, new_session_token)
    return {"session_id": str(new_row.id), "csrf_token": new_csrf_token}


@router.get("/api/session/me", response_model=ProfileResponse)
def browser_session_me(
    browser_auth: BrowserAuthContext = Depends(get_browser_auth),
) -> ProfileResponse:
    return ProfileResponse.model_validate(browser_auth.profile)


@router.post("/api/session/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout_browser_session(
    response: Response,
    browser_auth: BrowserAuthContext = Depends(get_browser_auth_with_csrf),
    db: Session = Depends(get_db),
) -> Response:
    row = db.get(BrowserSession, browser_auth.session_id)
    if row is not None:
        row.revoked_at = utc_now()
        db.commit()
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/api/session/mcp-token")
def regenerate_mcp_token(
    browser_auth: BrowserAuthContext = Depends(get_browser_auth_with_csrf),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Revoke existing mcp:commerce tokens for this user and issue a fresh scoped MCP bearer token."""
    check_rate_limit(f"mcp_regen:{browser_auth.user_id}", limit=10, window_seconds=60)
    now = utc_now()
    db.execute(
        update(AccessToken)
        .where(
            AccessToken.user_id == browser_auth.user_id,
            AccessToken.scope == "mcp:commerce",
            AccessToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    mcp_token, _ = issue_access_token(db, browser_auth.user_id, scope="mcp:commerce")
    db.commit()
    return {"mcp_token": mcp_token}
