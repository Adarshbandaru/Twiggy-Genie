"""Interactive browser-session REST endpoints for high-value (> ₹2,000) order review & approval.

Intentionally outside the 8-tool MCP surface AND protected by:
1. Separate interactive browser session cookie (HttpOnly, SameSite=Strict, env-driven Secure)
2. Strict Origin allowlist + X-CSRF-Token header
3. Single-use review nonce + echoed total & cart_hash
4. Verified WebAuthn ES256 assertion (UP + UV flags, RP ID hash, Origin, monotonic sign_count)
   bound to (user_id, confirmation_id, cart_hash, total_amount).

MCP/evaluation bearer tokens are strictly rejected with 403 HUMAN_SESSION_REQUIRED.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.browser_auth import BrowserAuthContext, get_browser_auth, get_browser_auth_with_csrf
from app.commerce import CommerceError, CommerceService
from app.db import get_db
from app.rate_limit import check_rate_limit
from app.webauthn import WebAuthnError, verify_high_value_assertion

router = APIRouter(prefix="/api/orders", tags=["orders"])

_STATUS_MAP = {
    "NOT_FOUND": status.HTTP_404_NOT_FOUND,
    "CONFIRMATION_ALREADY_USED": status.HTTP_409_CONFLICT,
    "CONFIRMATION_EXPIRED": status.HTTP_410_GONE,
    "CART_MODIFIED": status.HTTP_409_CONFLICT,
    "RESTAURANT_CLOSED": status.HTTP_409_CONFLICT,
    "DIET_VIOLATION": status.HTTP_409_CONFLICT,
    "ALLERGEN_CONFLICT": status.HTTP_409_CONFLICT,
    "HIGH_VALUE_CONFIRMATION_REQUIRED": status.HTTP_403_FORBIDDEN,
    "VALIDATION_ERROR": status.HTTP_422_UNPROCESSABLE_CONTENT,
}


class WebAuthnAssertionPayload(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    credential_id: str = Field(min_length=1, max_length=512)
    client_data_json: str = Field(min_length=1, max_length=4096)
    authenticator_data: str = Field(min_length=1, max_length=4096)
    signature: str = Field(min_length=1, max_length=2048)
    user_handle: str | None = Field(default=None, max_length=512)


class HighValueApprovalRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    confirmation_token: str = Field(min_length=16, max_length=256)
    human_approval_nonce: str = Field(min_length=16, max_length=256)
    acknowledged_total: str = Field(min_length=1, max_length=32)
    acknowledged_cart_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    webauthn_assertion: WebAuthnAssertionPayload


@router.get("")
def list_order_history(
    limit: int = 20,
    offset: int = 0,
    auth: BrowserAuthContext = Depends(get_browser_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    return CommerceService(db).list_orders(auth.user_id, limit=limit, offset=offset)


@router.get("/{order_id}")
def get_order_history_detail(
    order_id: UUID,
    auth: BrowserAuthContext = Depends(get_browser_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return CommerceService(db).get_order_history_detail(auth.user_id, order_id)
    except CommerceError as exc:
        raise _handle_error(db, exc) from exc


def _handle_error(db: Session, exc: CommerceError) -> HTTPException:
    db.rollback()
    http_status = _STATUS_MAP.get(exc.code, status.HTTP_400_BAD_REQUEST)
    return HTTPException(
        status_code=http_status,
        detail={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
    )


@router.get("/confirmations/{confirmation_id}/review")
def review_high_value_order(
    confirmation_id: UUID,
    auth: BrowserAuthContext = Depends(get_browser_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return CommerceService(db).get_high_value_review(auth.user_id, auth.profile, confirmation_id)
    except CommerceError as exc:
        raise _handle_error(db, exc) from exc


@router.post("/confirmations/{confirmation_id}/review-nonce")
def issue_high_value_review_nonce(
    confirmation_id: UUID,
    auth: BrowserAuthContext = Depends(get_browser_auth_with_csrf),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_rate_limit(f"review_nonce:{auth.user_id}", limit=20, window_seconds=60)
    svc = CommerceService(db)
    try:
        result = svc.issue_high_value_review_nonce(auth.user_id, auth.profile, confirmation_id)
        db.commit()
        return result
    except CommerceError as exc:
        raise _handle_error(db, exc) from exc


@router.post("/high-value-approval")
def approve_high_value_order(
    payload: HighValueApprovalRequest,
    auth: BrowserAuthContext = Depends(get_browser_auth_with_csrf),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    check_rate_limit(f"hv_approve:{auth.user_id}", limit=10, window_seconds=60)
    svc = CommerceService(db)
    try:
        # 1. Revalidate confirmation, live cart, nonce, echoed total/hash FIRST
        result = svc.approve_high_value(
            auth.user_id,
            auth.profile,
            payload.confirmation_token,
            payload.human_approval_nonce,
            payload.acknowledged_total,
            payload.acknowledged_cart_hash,
            True,
            verified_by_webauthn=True,
        )
        # 2. Verify cryptographic WebAuthn ES256 assertion bound to exact confirmation/cart/total
        from decimal import Decimal
        cred = verify_high_value_assertion(
            db,
            user_id=auth.user_id,
            confirmation_id=UUID(result["confirmation_id"]),
            cart_hash=payload.acknowledged_cart_hash,
            total_amount=Decimal(result["total_amount"]),
            credential_id=payload.webauthn_assertion.credential_id,
            client_data_json_b64=payload.webauthn_assertion.client_data_json,
            authenticator_data_b64=payload.webauthn_assertion.authenticator_data,
            signature_b64=payload.webauthn_assertion.signature,
        )
        from app.models import HighValueApproval
        from sqlalchemy import select
        hv = db.scalar(
            select(HighValueApproval).where(HighValueApproval.confirmation_id == UUID(result["confirmation_id"]))
        )
        if hv is not None:
            hv.credential_id = cred.id
            hv.verified_by_webauthn = True
        db.commit()
        return result
    except WebAuthnError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": exc.code, "message": exc.message, "details": {}}},
        ) from exc
    except CommerceError as exc:
        raise _handle_error(db, exc) from exc
