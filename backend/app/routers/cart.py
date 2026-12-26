"""Authenticated REST cart endpoints (outside the exact 8-tool MCP surface).

Enforces strict user ownership derived solely from the bearer token, validates dish IDs
and quantity bounds, and delegates all mutations/pricing to CommerceService.
"""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth import AuthContext, get_current_auth
from app.commerce import CommerceError, CommerceService, MAX_QUANTITY_PER_DISH
from app.db import get_db
from app.rate_limit import check_rate_limit

router = APIRouter(prefix="/api/cart", tags=["cart"])

_DISH_ID_PATTERN = r"^D\d{4}$"
_DISH_ID_RE = re.compile(_DISH_ID_PATTERN)

_STATUS_MAP = {
    "NOT_FOUND": status.HTTP_404_NOT_FOUND,
    "RESTAURANT_CLOSED": status.HTTP_409_CONFLICT,
    "RESTAURANT_MISMATCH": status.HTTP_409_CONFLICT,
    "DIET_VIOLATION": status.HTTP_409_CONFLICT,
    "ALLERGEN_CONFLICT": status.HTTP_409_CONFLICT,
    "VALIDATION_ERROR": status.HTTP_422_UNPROCESSABLE_CONTENT,
}


class UpdateCartItemQuantityRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    quantity: int = Field(ge=0, le=MAX_QUANTITY_PER_DISH)


def _handle_error(db: Session, exc: CommerceError) -> HTTPException:
    db.rollback()
    http_status = _STATUS_MAP.get(exc.code, status.HTTP_400_BAD_REQUEST)
    return HTTPException(
        status_code=http_status,
        detail={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
    )


def _validate_dish_id(dish_id: str) -> None:
    if not _DISH_ID_RE.fullmatch(dish_id):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "dish_id must match format D0001..D3000",
                    "details": {},
                }
            },
        )


@router.get("")
def get_cart(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return CommerceService(db).view_cart(auth.user_id, auth.profile)


@router.patch("/items/{dish_id}")
def update_cart_item(
    payload: UpdateCartItemQuantityRequest,
    dish_id: str = Path(..., min_length=5, max_length=5),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _validate_dish_id(dish_id)
    check_rate_limit(f"cart_mut:{auth.user_id}", limit=120, window_seconds=60)
    svc = CommerceService(db)
    try:
        result = svc.set_cart_item_quantity(auth.user_id, auth.profile, dish_id, payload.quantity)
        db.commit()
        return result
    except CommerceError as exc:
        raise _handle_error(db, exc) from exc


@router.delete("/items/{dish_id}")
def delete_cart_item(
    dish_id: str = Path(..., min_length=5, max_length=5),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _validate_dish_id(dish_id)
    check_rate_limit(f"cart_mut:{auth.user_id}", limit=120, window_seconds=60)
    svc = CommerceService(db)
    try:
        result = svc.remove_cart_item(auth.user_id, auth.profile, dish_id)
        db.commit()
        return result
    except CommerceError as exc:
        raise _handle_error(db, exc) from exc


@router.delete("")
def clear_cart(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_rate_limit(f"cart_mut:{auth.user_id}", limit=60, window_seconds=60)
    svc = CommerceService(db)
    try:
        result = svc.clear_cart(auth.user_id, auth.profile)
        db.commit()
        return result
    except CommerceError as exc:
        raise _handle_error(db, exc) from exc
