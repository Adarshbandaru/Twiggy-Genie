"""WebAuthn/passkey enrollment & high-value approval challenge endpoints.

All endpoints strictly require an interactive browser session + Origin + X-CSRF-Token.
MCP/evaluation bearer tokens are strictly rejected with 403 HUMAN_SESSION_REQUIRED.
"""

from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.browser_auth import BrowserAuthContext, get_browser_auth_with_csrf
from app.commerce import HIGH_VALUE_THRESHOLD
from app.config import settings
from app.db import get_db
from app.models import OrderConfirmation
from app.rate_limit import check_rate_limit
from app.webauthn import (
    WebAuthnError,
    issue_webauthn_challenge,
    register_es256_credential,
)

router = APIRouter(prefix="/api/webauthn", tags=["webauthn"])


class RegisterVerifyRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    challenge: str = Field(min_length=16, max_length=256)
    credential_id: str = Field(min_length=1, max_length=512)
    public_key_pem: str = Field(min_length=32, max_length=4096)


class ApprovalOptionsRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    confirmation_id: str = Field(min_length=32, max_length=64)


@router.post("/register/options")
def webauthn_register_options(
    auth: BrowserAuthContext = Depends(get_browser_auth_with_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    check_rate_limit(f"wa_reg:{auth.user_id}", limit=10, window_seconds=60)
    challenge, row = issue_webauthn_challenge(db, user_id=auth.user_id, purpose="register")
    db.commit()
    return {
        "challenge": challenge,
        "rp_id": settings.webauthn_rp_id,
        "user_id": str(auth.user_id),
        "expires_at": row.expires_at.isoformat(),
    }


@router.post("/register/verify", status_code=status.HTTP_201_CREATED)
def webauthn_register_verify(
    payload: RegisterVerifyRequest,
    auth: BrowserAuthContext = Depends(get_browser_auth_with_csrf),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    try:
        cred = register_es256_credential(
            db,
            user_id=auth.user_id,
            challenge=payload.challenge,
            credential_id=payload.credential_id,
            public_key_pem=payload.public_key_pem,
        )
        db.commit()
        return {"id": str(cred.id), "credential_id": cred.credential_id}
    except WebAuthnError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": exc.code, "message": exc.message, "details": {}}},
        ) from exc


@router.post("/approval/options")
def webauthn_approval_options(
    payload: ApprovalOptionsRequest,
    auth: BrowserAuthContext = Depends(get_browser_auth_with_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    check_rate_limit(f"wa_appr:{auth.user_id}", limit=20, window_seconds=60)
    try:
        cid = UUID(payload.confirmation_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"error": {"code": "VALIDATION_ERROR", "message": "Invalid confirmation_id UUID", "details": {}}},
        ) from exc

    conf = db.scalar(
        select(OrderConfirmation).where(
            OrderConfirmation.id == cid,
            OrderConfirmation.user_id == auth.user_id,
        )
    )
    if conf is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": "Confirmation not found", "details": {}}},
        )
    if conf.consumed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "CONFIRMATION_ALREADY_USED", "message": "Confirmation already used", "details": {}}},
        )
    if Decimal(conf.total_amount) <= HIGH_VALUE_THRESHOLD:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"error": {"code": "VALIDATION_ERROR", "message": "High-value approval not required", "details": {}}},
        )

    challenge, row = issue_webauthn_challenge(
        db,
        user_id=auth.user_id,
        purpose="approve_high_value",
        confirmation_id=conf.id,
        cart_hash=conf.cart_hash,
        total_amount=conf.total_amount,
    )
    db.commit()
    return {
        "challenge": challenge,
        "rp_id": settings.webauthn_rp_id,
        "confirmation_id": str(conf.id),
        "cart_hash": conf.cart_hash,
        "total_amount": f"{conf.total_amount:.2f}",
        "expires_at": row.expires_at.isoformat(),
    }
