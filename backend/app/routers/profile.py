"""Authenticated profile and delivery address endpoints (strict user ownership)."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import AuthContext, get_current_auth
from app.db import get_db
from app.models import DeliveryAddress, User
from app.schemas import (
    AddressCreateRequest,
    AddressResponse,
    AddressUpdateRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    validate_city_coordinates,
)

router = APIRouter(prefix="/api", tags=["profile"])


def _not_found(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"error": {"code": "NOT_FOUND", "message": message, "details": {}}},
    )


def _conflict(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={"error": {"code": "CONFLICT", "message": message, "details": {}}},
    )


def _lock_user_row(db: Session, user_id: UUID) -> None:
    """Serialize per-user default-address mutations using SELECT ... FOR UPDATE."""
    locked_id = db.scalar(select(User.id).where(User.id == user_id).with_for_update())
    if locked_id is None:
        raise _not_found("User not found")


def _get_owned_address(db: Session, user_id: UUID, address_id: UUID) -> DeliveryAddress:
    stmt = select(DeliveryAddress).where(
        DeliveryAddress.id == address_id,
        DeliveryAddress.user_id == user_id,
    )
    address = db.scalar(stmt)
    if address is None:
        raise _not_found("Delivery address not found")
    return address


def _clear_default_address(db: Session, user_id: UUID) -> None:
    db.execute(
        update(DeliveryAddress)
        .where(DeliveryAddress.user_id == user_id, DeliveryAddress.is_default.is_(True))
        .values(is_default=False)
    )
    # Flush immediately so PostgreSQL evaluates the partial unique index in order.
    db.flush()


@router.get("/profile", response_model=ProfileResponse)
def read_profile(auth: AuthContext = Depends(get_current_auth)) -> ProfileResponse:
    return ProfileResponse.model_validate(auth.profile)


@router.patch("/profile", response_model=ProfileResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    fields = payload.model_fields_set
    if "diet" in fields and payload.diet is not None:
        auth.profile.diet = payload.diet
    if "allergens" in fields and payload.allergens is not None:
        auth.profile.allergens = list(payload.allergens)
    if "city" in fields and payload.city is not None:
        auth.profile.city = payload.city
    if "budget" in fields:
        auth.profile.budget = payload.budget
    db.commit()
    db.refresh(auth.profile)
    return ProfileResponse.model_validate(auth.profile)


@router.post("/addresses", response_model=AddressResponse, status_code=status.HTTP_201_CREATED)
def create_address(
    payload: AddressCreateRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> AddressResponse:
    try:
        if payload.is_default:
            _lock_user_row(db, auth.user_id)
            _clear_default_address(db, auth.user_id)

        address = DeliveryAddress(
            user_id=auth.user_id,
            label=payload.label,
            address_line=payload.address_line,
            city=payload.city,
            lat=payload.lat,
            lng=payload.lng,
            is_default=payload.is_default,
        )
        db.add(address)
        db.commit()
        db.refresh(address)
        return AddressResponse.model_validate(address)
    except IntegrityError as exc:
        db.rollback()
        raise _conflict("Default address conflict; please retry") from exc


@router.get("/addresses", response_model=list[AddressResponse])
def list_addresses(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[AddressResponse]:
    stmt = (
        select(DeliveryAddress)
        .where(DeliveryAddress.user_id == auth.user_id)
        .order_by(DeliveryAddress.is_default.desc(), DeliveryAddress.created_at.asc())
    )
    rows = list(db.scalars(stmt))
    return [AddressResponse.model_validate(r) for r in rows]


@router.get("/addresses/{address_id}", response_model=AddressResponse)
def get_address(
    address_id: UUID,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> AddressResponse:
    return AddressResponse.model_validate(_get_owned_address(db, auth.user_id, address_id))


@router.patch("/addresses/{address_id}", response_model=AddressResponse)
def update_address(
    address_id: UUID,
    payload: AddressUpdateRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> AddressResponse:
    try:
        if payload.is_default is True:
            _lock_user_row(db, auth.user_id)

        address = _get_owned_address(db, auth.user_id, address_id)
        fields = payload.model_fields_set

        if payload.is_default is True:
            _clear_default_address(db, auth.user_id)

        for attr in ("label", "address_line", "city", "lat", "lng"):
            if attr in fields and getattr(payload, attr) is not None:
                setattr(address, attr, getattr(payload, attr))
        if "is_default" in fields and payload.is_default is not None:
            address.is_default = payload.is_default

        try:
            validate_city_coordinates(address.city, address.lat, address.lng)
        except ValueError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"error": {"code": "VALIDATION_ERROR", "message": str(exc), "details": {}}},
            ) from exc

        db.commit()
        db.refresh(address)
        return AddressResponse.model_validate(address)
    except IntegrityError as exc:
        db.rollback()
        raise _conflict("Default address conflict; please retry") from exc


@router.delete("/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(
    address_id: UUID,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> Response:
    address = _get_owned_address(db, auth.user_id, address_id)
    db.delete(address)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/addresses/{address_id}/default", response_model=AddressResponse)
def set_default_address(
    address_id: UUID,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> AddressResponse:
    try:
        _lock_user_row(db, auth.user_id)
        address = _get_owned_address(db, auth.user_id, address_id)
        _clear_default_address(db, auth.user_id)
        address.is_default = True
        db.commit()
        db.refresh(address)
        return AddressResponse.model_validate(address)
    except IntegrityError as exc:
        db.rollback()
        raise _conflict("Default address conflict; please retry") from exc
