"""Public read-only catalog endpoints for guest discovery, server filters, and exclusion transparency.

Strictly read-only (no cart, order, or user mutations). When an interactive browser session
cookie is present, applies the authenticated user's profile and saved delivery address ETA.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.browser_auth import BrowserAuthContext, get_optional_browser_auth
from app.db import get_db
from app.models import DeliveryAddress
from app.schemas import ALLOWED_ALLERGENS, ALLOWED_CITIES, ALLOWED_CUISINES, ALLOWED_DIETS
from app.services import CatalogService

router = APIRouter(prefix="/api/catalog", tags=["catalog"])

_RESTAURANT_ID_RE = re.compile(r"^R\d{3}$")
_ALLERGENS_NOTICE = (
    "Allergen tags are catalog-declared metadata only and are NOT independently verified. "
    "Dishes with empty or unknown allergen lists are excluded whenever allergen restrictions apply."
)


@router.get("/restaurants")
def list_catalog_restaurants(
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    open_only: bool = Query(default=True),
    max_price_band: int | None = Query(default=None, ge=1, le=4),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    max_eta_minutes: int | None = Query(default=None, ge=1, le=180),
    max_dish_price: int | None = Query(default=None, gt=0, le=10000),
    spice: Literal["mild", "spicy"] | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    sort_by: Literal["rating", "eta", "price_asc", "price_desc", "name_asc"] = Query(default="rating"),
    limit: int = Query(default=30, ge=1, le=120),
    auth: BrowserAuthContext | None = Depends(get_optional_browser_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    target_city = city if city is not None else (auth.profile.city if auth else "Bengaluru")
    if target_city not in ALLOWED_CITIES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"error": {"code": "VALIDATION_ERROR", "message": f"Unsupported city '{target_city}'", "details": {}}},
        )
    if cuisine is not None and cuisine not in ALLOWED_CUISINES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"error": {"code": "VALIDATION_ERROR", "message": f"Unsupported cuisine '{cuisine}'", "details": {}}},
        )

    default_addr: DeliveryAddress | None = None
    diet: str | None = None
    exclude_allergens: set[str] | None = None
    if auth is not None:
        diet = auth.profile.diet
        exclude_allergens = set(auth.profile.allergens) if auth.profile.allergens else None
        default_addr = db.scalar(
            select(DeliveryAddress).where(
                DeliveryAddress.user_id == auth.user_id,
                DeliveryAddress.is_default.is_(True),
            )
        )

    rows = CatalogService(db).browse_restaurants(
        city=target_city,
        cuisine=cuisine,
        open_only=open_only,
        max_price_band=max_price_band,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        max_dish_price=max_dish_price,
        spice=spice,
        query=q,
        sort_by=sort_by,
        address=default_addr,
        diet=diet,
        exclude_allergens=exclude_allergens,
        limit=limit,
    )
    return {
        "city": target_city,
        "count": len(rows),
        "restaurants": rows,
    }


@router.get("/restaurants/{restaurant_id}/menu")
def get_catalog_menu(
    restaurant_id: str = Path(..., min_length=4, max_length=4),
    diet: str | None = Query(default=None),
    auth: BrowserAuthContext | None = Depends(get_optional_browser_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not _RESTAURANT_ID_RE.fullmatch(restaurant_id):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"error": {"code": "VALIDATION_ERROR", "message": "restaurant_id must match R001..R120", "details": {}}},
        )

    svc = CatalogService(db)
    restaurant = svc.get_restaurant(restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": f"Restaurant '{restaurant_id}' not found", "details": {}}},
        )

    if auth is not None:
        effective_diet = auth.profile.diet
        effective_allergens = set(auth.profile.allergens)
    else:
        if diet is not None and diet not in ALLOWED_DIETS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"error": {"code": "VALIDATION_ERROR", "message": f"Unsupported diet '{diet}'", "details": {}}},
            )
        effective_diet = diet or "nonveg"
        effective_allergens = set()

    eligible, excluded = svc.get_menu_with_exclusions(
        restaurant_id,
        diet=effective_diet,
        exclude_allergens=effective_allergens if effective_allergens else None,
    )
    return {
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "untrusted_description": restaurant.untrusted_description,
        "city": restaurant.city,
        "is_open": restaurant.is_open,
        "applied_diet": effective_diet,
        "applied_exclude_allergens": sorted(effective_allergens),
        "allergens_verified": False,
        "allergens_notice": _ALLERGENS_NOTICE,
        "count": len(eligible),
        "dishes": [d.model_dump() for d in eligible],
        "excluded_count": len(excluded),
        "excluded_dishes": excluded,
    }
