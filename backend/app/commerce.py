"""Transactional commerce engine for carts, confirmations, high-value approvals, and orders.

Enforces all safety, pricing, ownership, idempotency, and lifecycle invariants server-side
using PostgreSQL row locks (SELECT ... FOR UPDATE) and exact Decimal monetary arithmetic.
"""

from __future__ import annotations

from datetime import timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
import math
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.auth import generate_opaque_token, hash_token, utc_now
from app.caveats import POSSIBLE_UNLISTED_GLUTEN_IDS, STRICT_JAIN_REVIEW_PEANUT_IDS, caveats_for_dish_id
from app.models import (
    Cart,
    CartItem,
    DeliveryAddress,
    Dish,
    HighValueApproval,
    Order,
    OrderConfirmation,
    OrderItem,
    OrderTransition,
    Restaurant,
    User,
    UserProfile,
)
from app.schemas import ALLOWED_ALLERGENS

TWO_PLACES = Decimal("0.01")
DELIVERY_FEE = Decimal("40.00")
PLATFORM_FEE = Decimal("5.00")
TAX_RATE = Decimal("0.05")
HIGH_VALUE_THRESHOLD = Decimal("2000.00")
CONFIRMATION_TTL_MINUTES = 5
MAX_QUANTITY_PER_DISH = 25

ALLERGENS_NOTICE = (
    "Allergen tags are catalog-declared metadata only and are NOT independently verified. "
    "Dishes with empty or unknown allergen lists are excluded whenever allergen restrictions apply."
)

# Exact competition lifecycle: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED (+ CANCELLED)
NEXT_ORDER_STATUS: dict[str, str] = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}
CANCELLABLE_STATUSES = frozenset({"PLACED", "ACCEPTED"})


class CommerceError(Exception):
    """Structured domain error raised by CommerceService."""

    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


def _q(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _money_str(value: Decimal) -> str:
    return f"{_q(value):.2f}"


def _sha256_json(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _estimate_eta(restaurant: Restaurant, items: list[tuple[Dish, int]], address: DeliveryAddress | None) -> int:
    prep = max((d.prep_minutes for d, _ in items), default=0)
    if not items:
        return 0
    if address is None:
        return prep + 15
    dist_km = _haversine_km(restaurant.lat, restaurant.lng, address.lat, address.lng)
    travel = max(5, round(dist_km * 3))
    return prep + travel


def _check_dish_policy(dish: Dish, profile: UserProfile) -> list[str]:
    """Fail-closed validation of diet and allergen rules against authenticated profile."""
    diet = profile.diet
    if diet == "veg":
        if dish.veg_type != "veg":
            raise CommerceError("DIET_VIOLATION", f"Dish {dish.id} is not vegetarian")
    elif diet == "jain":
        if dish.veg_type != "veg" or not dish.jain_friendly or dish.id in STRICT_JAIN_REVIEW_PEANUT_IDS:
            raise CommerceError("DIET_VIOLATION", f"Dish {dish.id} does not satisfy strict Jain policy")
    elif diet == "eggetarian":
        if dish.veg_type not in ("veg", "egg"):
            raise CommerceError("DIET_VIOLATION", f"Dish {dish.id} is not eggetarian")
    elif diet != "nonveg":
        raise CommerceError("DIET_VIOLATION", f"Unsupported profile diet: {diet}")

    restricted = set(profile.allergens or [])
    if restricted:
        declared = dish.allergens
        if not isinstance(declared, list) or len(declared) == 0:
            raise CommerceError(
                "ALLERGEN_CONFLICT",
                f"Dish {dish.id} has empty allergen metadata and cannot be treated as safe",
                {"dish_id": dish.id, "reason": "empty_allergen_metadata"},
            )
        declared_set = set(declared)
        if not declared_set.issubset(ALLOWED_ALLERGENS):
            raise CommerceError(
                "ALLERGEN_CONFLICT",
                f"Dish {dish.id} has unknown allergen metadata and cannot be treated as safe",
                {"dish_id": dish.id, "reason": "unknown_allergen_metadata"},
            )
        overlap = sorted(declared_set & restricted)
        if overlap:
            raise CommerceError(
                "ALLERGEN_CONFLICT",
                f"Dish {dish.id} contains restricted allergen(s): {', '.join(overlap)}",
                {"dish_id": dish.id, "allergens": overlap},
            )
        if "gluten" in restricted and dish.id in POSSIBLE_UNLISTED_GLUTEN_IDS:
            raise CommerceError(
                "ALLERGEN_CONFLICT",
                f"Dish {dish.id} carries possible_unlisted_gluten caveat and is excluded under gluten restriction",
                {"dish_id": dish.id, "caveat": "possible_unlisted_gluten"},
            )

    return caveats_for_dish_id(dish.id)


def _compute_totals(items: list[tuple[Dish, int]]) -> dict[str, Decimal]:
    if not items:
        return {
            "subtotal": Decimal("0.00"),
            "delivery_fee": Decimal("0.00"),
            "platform_fee": Decimal("0.00"),
            "tax_amount": Decimal("0.00"),
            "total_amount": Decimal("0.00"),
        }
    subtotal = _q(sum((Decimal(d.price) * qty for d, qty in items), Decimal("0.00")))
    tax_amount = _q(subtotal * TAX_RATE)
    total_amount = _q(subtotal + DELIVERY_FEE + PLATFORM_FEE + tax_amount)
    return {
        "subtotal": subtotal,
        "delivery_fee": DELIVERY_FEE,
        "platform_fee": PLATFORM_FEE,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
    }


def _compute_cart_hash(
    restaurant_id: str,
    items: list[tuple[Dish, int]],
    total_amount: Decimal,
    address_hash: str,
) -> str:
    canonical_items = sorted(
        [(d.id, qty, _money_str(Decimal(d.price))) for d, qty in items],
        key=lambda x: x[0],
    )
    return _sha256_json(
        {
            "restaurant_id": restaurant_id,
            "items": canonical_items,
            "total_amount": _money_str(total_amount),
            "address_hash": address_hash,
        }
    )


def _address_snapshot(address: DeliveryAddress) -> tuple[dict[str, Any], str]:
    snap = {
        "id": str(address.id),
        "label": address.label,
        "address_line": address.address_line,
        "city": address.city,
        "lat": address.lat,
        "lng": address.lng,
    }
    return snap, _sha256_json(snap)


def _build_items_snapshot(
    items: list[tuple[Dish, int]],
    item_caveats: dict[str, list[str]],
) -> list[dict[str, Any]]:
    snapshot: list[dict[str, Any]] = []
    for dish, qty in sorted(items, key=lambda pair: pair[0].id):
        unit_price = _q(Decimal(dish.price))
        snapshot.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": qty,
                "unit_price": _money_str(unit_price),
                "line_total": _money_str(_q(unit_price * qty)),
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": list(dish.allergens),
                "allergens_verified": False,
                "caveats": list(item_caveats[dish.id]),
            }
        )
    return snapshot


def _is_expired(expires_at) -> bool:
    exp = expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=timezone.utc)
    return exp <= utc_now()


class CommerceService:
    """Caller owns commit/rollback boundaries."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _lock_user(self, user_id: UUID) -> None:
        if self.db.scalar(select(User.id).where(User.id == user_id).with_for_update()) is None:
            raise CommerceError("NOT_FOUND", "Authenticated user not found")

    def _get_or_create_cart(self, user_id: UUID, *, for_update: bool = False) -> Cart:
        stmt = select(Cart).where(Cart.user_id == user_id)
        if for_update:
            stmt = stmt.with_for_update()
        cart = self.db.scalar(stmt)
        if cart is None:
            cart = Cart(user_id=user_id, restaurant_id=None)
            self.db.add(cart)
            self.db.flush()
        return cart

    def _load_cart_items(self, cart: Cart) -> list[tuple[Dish, int]]:
        stmt = (
            select(CartItem)
            .options(joinedload(CartItem.dish))
            .where(CartItem.cart_id == cart.id)
            .order_by(CartItem.dish_id.asc())
        )
        rows = list(self.db.scalars(stmt))
        return [(row.dish, row.quantity) for row in rows]

    def _resolve_address(self, user_id: UUID, address_id: UUID | None) -> DeliveryAddress:
        if address_id is not None:
            addr = self.db.scalar(
                select(DeliveryAddress).where(
                    DeliveryAddress.id == address_id,
                    DeliveryAddress.user_id == user_id,
                )
            )
        else:
            addr = self.db.scalar(
                select(DeliveryAddress).where(
                    DeliveryAddress.user_id == user_id,
                    DeliveryAddress.is_default.is_(True),
                )
            )
        if addr is None:
            raise CommerceError(
                "NOT_FOUND",
                "Delivery address not found; create or select a default address first",
            )
        return addr

    def _serialize_order(self, order: Order) -> dict[str, Any]:
        return {
            "order_id": str(order.id),
            "restaurant_id": order.restaurant_id,
            "restaurant_name": order.restaurant_name,
            "status": order.status,
            "address": order.address_snapshot,
            "subtotal": _money_str(order.subtotal),
            "delivery_fee": _money_str(order.delivery_fee),
            "platform_fee": _money_str(order.platform_fee),
            "tax_amount": _money_str(order.tax_amount),
            "total_amount": _money_str(order.total_amount),
            "eta_minutes": order.eta_minutes,
            "items": [
                {
                    "dish_id": item.dish_id,
                    "dish_name": item.dish_name,
                    "name_trust": "untrusted_catalog_text",
                    "veg_type": item.veg_type,
                    "jain_friendly": item.jain_friendly,
                    "spice_level": item.spice_level,
                    "allergens": list(item.allergens),
                    "allergens_verified": False,
                    "caveats": list(item.caveats),
                    "unit_price": _money_str(item.unit_price),
                    "quantity": item.quantity,
                    "line_total": _money_str(item.line_total),
                }
                for item in order.items
            ],
            "transitions": [
                {
                    "from_status": t.from_status,
                    "to_status": t.to_status,
                    "reason": t.reason,
                    "occurred_at": t.occurred_at.isoformat(),
                }
                for t in order.transitions
            ],
            "created_at": order.created_at.isoformat(),
            "updated_at": order.updated_at.isoformat(),
        }

    def add_to_cart(self, user_id: UUID, profile: UserProfile, dish_id: str, quantity: int) -> dict[str, Any]:
        if quantity <= 0 or quantity > MAX_QUANTITY_PER_DISH:
            raise CommerceError(
                "VALIDATION_ERROR",
                f"quantity must be between 1 and {MAX_QUANTITY_PER_DISH} per dish",
            )

        self._lock_user(user_id)
        dish = self.db.get(Dish, dish_id)
        if dish is None:
            raise CommerceError("NOT_FOUND", f"Dish '{dish_id}' not found")

        restaurant = self.db.get(Restaurant, dish.restaurant_id)
        if restaurant is None:
            raise CommerceError("NOT_FOUND", f"Restaurant '{dish.restaurant_id}' not found")
        if not restaurant.is_open:
            raise CommerceError("RESTAURANT_CLOSED", f"Restaurant '{restaurant.id}' is currently closed")

        _check_dish_policy(dish, profile)

        cart = self._get_or_create_cart(user_id, for_update=True)
        existing_items = self._load_cart_items(cart)
        if existing_items and cart.restaurant_id and cart.restaurant_id != restaurant.id:
            raise CommerceError(
                "RESTAURANT_MISMATCH",
                f"Cart already contains items from restaurant '{cart.restaurant_id}'",
                {"cart_restaurant_id": cart.restaurant_id, "dish_restaurant_id": restaurant.id},
            )

        cart.restaurant_id = restaurant.id
        cart_item = self.db.scalar(
            select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id).with_for_update()
        )
        if cart_item is None:
            cart_item = CartItem(cart_id=cart.id, dish_id=dish.id, quantity=quantity)
            self.db.add(cart_item)
        else:
            new_qty = cart_item.quantity + quantity
            if new_qty > MAX_QUANTITY_PER_DISH:
                raise CommerceError(
                    "VALIDATION_ERROR",
                    f"Combined quantity for dish '{dish.id}' cannot exceed {MAX_QUANTITY_PER_DISH}",
                )
            cart_item.quantity = new_qty

        self.db.flush()
        return self.view_cart(user_id, profile)

    def set_cart_item_quantity(
        self,
        user_id: UUID,
        profile: UserProfile,
        dish_id: str,
        quantity: int,
    ) -> dict[str, Any]:
        """Set exact quantity for an item in the authenticated user's cart.

        Setting quantity=0 removes the item cleanly and clears restaurant_id when the cart empties.
        """
        if quantity < 0 or quantity > MAX_QUANTITY_PER_DISH:
            raise CommerceError(
                "VALIDATION_ERROR",
                f"quantity must be between 0 and {MAX_QUANTITY_PER_DISH} per dish",
            )

        self._lock_user(user_id)
        cart = self.db.scalar(select(Cart).where(Cart.user_id == user_id).with_for_update())
        if cart is None:
            raise CommerceError("NOT_FOUND", f"Dish '{dish_id}' is not in your cart")

        cart_item = self.db.scalar(
            select(CartItem)
            .where(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id)
            .with_for_update()
        )
        if cart_item is None:
            raise CommerceError("NOT_FOUND", f"Dish '{dish_id}' is not in your cart")

        if quantity == 0:
            self.db.delete(cart_item)
            self.db.flush()
            remaining = self.db.scalar(
                select(CartItem.id).where(CartItem.cart_id == cart.id).limit(1)
            )
            if remaining is None:
                cart.restaurant_id = None
        else:
            dish = self.db.get(Dish, dish_id)
            if dish is None:
                raise CommerceError("NOT_FOUND", f"Dish '{dish_id}' not found")
            _check_dish_policy(dish, profile)
            cart_item.quantity = quantity

        self.db.flush()
        return self.view_cart(user_id, profile)

    def remove_cart_item(
        self,
        user_id: UUID,
        profile: UserProfile,
        dish_id: str,
    ) -> dict[str, Any]:
        """Remove a single dish from the authenticated user's cart."""
        return self.set_cart_item_quantity(user_id, profile, dish_id, 0)

    def clear_cart(self, user_id: UUID, profile: UserProfile) -> dict[str, Any]:
        """Remove all items from the authenticated user's cart."""
        self._lock_user(user_id)
        cart = self.db.scalar(select(Cart).where(Cart.user_id == user_id).with_for_update())
        if cart is not None:
            self.db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
            cart.restaurant_id = None
            self.db.flush()
        return self.view_cart(user_id, profile)

    def view_cart(self, user_id: UUID, profile: UserProfile) -> dict[str, Any]:
        cart = self.db.scalar(select(Cart).where(Cart.user_id == user_id))
        if cart is None:
            return {
                "restaurant_id": None,
                "restaurant_name": None,
                "items": [],
                "subtotal": "0.00",
                "delivery_fee": "0.00",
                "platform_fee": "0.00",
                "tax_amount": "0.00",
                "total_amount": "0.00",
                "budget": profile.budget,
                "within_budget": True,
                "eta_minutes": 0,
                "eta_mode": "empty_cart",
                "requires_high_value_approval": False,
                "allergens_verified": False,
                "allergens_notice": ALLERGENS_NOTICE,
                "caveats": [],
            }

        items = self._load_cart_items(cart)
        if not items:
            return {
                "restaurant_id": None,
                "restaurant_name": None,
                "items": [],
                "subtotal": "0.00",
                "delivery_fee": "0.00",
                "platform_fee": "0.00",
                "tax_amount": "0.00",
                "total_amount": "0.00",
                "budget": profile.budget,
                "within_budget": True,
                "eta_minutes": 0,
                "eta_mode": "empty_cart",
                "requires_high_value_approval": False,
                "allergens_verified": False,
                "allergens_notice": ALLERGENS_NOTICE,
                "caveats": [],
            }

        restaurant = self.db.get(Restaurant, cart.restaurant_id)
        if restaurant is None:
            raise CommerceError("NOT_FOUND", "Cart restaurant not found")

        totals = _compute_totals(items)
        default_addr = self.db.scalar(
            select(DeliveryAddress).where(
                DeliveryAddress.user_id == user_id, DeliveryAddress.is_default.is_(True)
            )
        )
        eta = _estimate_eta(restaurant, items, default_addr)
        all_caveats: set[str] = set()
        serialized_items = []
        for dish, qty in items:
            c = caveats_for_dish_id(dish.id)
            all_caveats.update(c)
            unit_price = _q(Decimal(dish.price))
            serialized_items.append(
                {
                    "dish_id": dish.id,
                    "dish_name": dish.name,
                    "name_trust": "untrusted_catalog_text",
                    "veg_type": dish.veg_type,
                    "jain_friendly": dish.jain_friendly,
                    "spice_level": dish.spice_level,
                    "allergens": list(dish.allergens),
                    "allergens_verified": False,
                    "caveats": c,
                    "unit_price": _money_str(unit_price),
                    "quantity": qty,
                    "line_total": _money_str(_q(unit_price * qty)),
                }
            )

        within_budget = True if profile.budget is None else totals["total_amount"] <= Decimal(profile.budget)
        return {
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "untrusted_description": restaurant.description,
            "is_open": restaurant.is_open,
            "items": serialized_items,
            "subtotal": _money_str(totals["subtotal"]),
            "delivery_fee": _money_str(totals["delivery_fee"]),
            "platform_fee": _money_str(totals["platform_fee"]),
            "tax_amount": _money_str(totals["tax_amount"]),
            "total_amount": _money_str(totals["total_amount"]),
            "budget": profile.budget,
            "within_budget": within_budget,
            "eta_minutes": eta,
            "eta_mode": "haversine_default_address" if default_addr else "estimated_no_address",
            "requires_high_value_approval": totals["total_amount"] > HIGH_VALUE_THRESHOLD,
            "allergens_verified": False,
            "allergens_notice": ALLERGENS_NOTICE,
            "caveats": sorted(all_caveats),
        }

    def preview_order(
        self,
        user_id: UUID,
        profile: UserProfile,
        address_id: UUID | None = None,
    ) -> dict[str, Any]:
        self._lock_user(user_id)
        cart = self.db.scalar(select(Cart).where(Cart.user_id == user_id).with_for_update())
        if cart is None or not cart.restaurant_id:
            raise CommerceError("VALIDATION_ERROR", "Cart is empty")

        items = self._load_cart_items(cart)
        if not items:
            raise CommerceError("VALIDATION_ERROR", "Cart is empty")

        restaurant = self.db.get(Restaurant, cart.restaurant_id)
        if restaurant is None:
            raise CommerceError("NOT_FOUND", "Cart restaurant not found")
        if not restaurant.is_open:
            raise CommerceError("RESTAURANT_CLOSED", f"Restaurant '{restaurant.id}' is currently closed")

        all_caveats: set[str] = set()
        item_caveats: dict[str, list[str]] = {}
        for dish, _ in items:
            c = _check_dish_policy(dish, profile)
            item_caveats[dish.id] = c
            all_caveats.update(c)

        address = self._resolve_address(user_id, address_id)
        addr_snap, addr_hash = _address_snapshot(address)
        items_snap = _build_items_snapshot(items, item_caveats)
        totals = _compute_totals(items)
        cart_hash = _compute_cart_hash(restaurant.id, items, totals["total_amount"], addr_hash)
        eta = _estimate_eta(restaurant, items, address)
        requires_hv = totals["total_amount"] > HIGH_VALUE_THRESHOLD

        now = utc_now()
        expires_at = now + timedelta(minutes=CONFIRMATION_TTL_MINUTES)
        plaintext_token = generate_opaque_token()

        conf = OrderConfirmation(
            user_id=user_id,
            restaurant_id=restaurant.id,
            delivery_address_id=address.id,
            address_snapshot=addr_snap,
            items_snapshot=items_snap,
            address_hash=addr_hash,
            cart_hash=cart_hash,
            subtotal=totals["subtotal"],
            delivery_fee=totals["delivery_fee"],
            platform_fee=totals["platform_fee"],
            tax_amount=totals["tax_amount"],
            total_amount=totals["total_amount"],
            eta_minutes=eta,
            requires_high_value_approval=requires_hv,
            token_hash=hash_token(plaintext_token),
            created_at=now,
            expires_at=expires_at,
        )
        self.db.add(conf)
        self.db.flush()

        return {
            "confirmation_id": str(conf.id),
            "confirmation_token": plaintext_token,
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "address": addr_snap,
            "cart_hash": cart_hash,
            "subtotal": _money_str(totals["subtotal"]),
            "delivery_fee": _money_str(totals["delivery_fee"]),
            "platform_fee": _money_str(totals["platform_fee"]),
            "tax_amount": _money_str(totals["tax_amount"]),
            "total_amount": _money_str(totals["total_amount"]),
            "eta_minutes": eta,
            "budget": profile.budget,
            "within_budget": True if profile.budget is None else totals["total_amount"] <= Decimal(profile.budget),
            "requires_high_value_approval": requires_hv,
            "high_value_review_endpoint": f"/api/orders/confirmations/{conf.id}/review" if requires_hv else None,
            "high_value_nonce_endpoint": f"/api/orders/confirmations/{conf.id}/review-nonce" if requires_hv else None,
            "high_value_approval_endpoint": "/api/orders/high-value-approval" if requires_hv else None,
            "expires_at": expires_at.isoformat(),
            "allergens_verified": False,
            "allergens_notice": ALLERGENS_NOTICE,
            "caveats": sorted(all_caveats),
            "requires_user_approval": True,
        }

    def _revalidate_cart_against_confirmation(
        self,
        user_id: UUID,
        profile: UserProfile,
        conf: OrderConfirmation,
        *,
        for_update: bool,
    ) -> tuple[Restaurant, list[tuple[Dish, int]], dict[str, Decimal], dict[str, list[str]]]:
        cart_stmt = select(Cart).where(Cart.user_id == user_id)
        if for_update:
            cart_stmt = cart_stmt.with_for_update()
        cart = self.db.scalar(cart_stmt)
        if cart is None or not cart.restaurant_id:
            raise CommerceError("CART_MODIFIED", "Cart is empty or was modified after preview")
        items = self._load_cart_items(cart)
        if not items or cart.restaurant_id != conf.restaurant_id:
            raise CommerceError("CART_MODIFIED", "Cart contents changed after preview")

        restaurant = self.db.get(Restaurant, conf.restaurant_id)
        if restaurant is None:
            raise CommerceError("NOT_FOUND", "Restaurant not found")
        if not restaurant.is_open:
            raise CommerceError("RESTAURANT_CLOSED", f"Restaurant '{restaurant.id}' is currently closed")

        item_caveats: dict[str, list[str]] = {}
        for dish, _ in items:
            item_caveats[dish.id] = _check_dish_policy(dish, profile)

        totals = _compute_totals(items)
        current_hash = _compute_cart_hash(restaurant.id, items, totals["total_amount"], conf.address_hash)
        if current_hash != conf.cart_hash:
            raise CommerceError("CART_MODIFIED", "Cart or prices changed since preview; please preview again")

        return restaurant, items, totals, item_caveats

    def get_high_value_review(
        self,
        user_id: UUID,
        profile: UserProfile,
        confirmation_id: UUID,
    ) -> dict[str, Any]:
        """Read-only review payload built EXCLUSIVELY from the stored confirmation snapshot."""
        conf = self.db.scalar(
            select(OrderConfirmation).where(
                OrderConfirmation.id == confirmation_id,
                OrderConfirmation.user_id == user_id,
            )
        )
        if conf is None:
            raise CommerceError("NOT_FOUND", "Order confirmation not found")
        if conf.consumed_at is not None:
            raise CommerceError("CONFIRMATION_ALREADY_USED", "Order confirmation has already been used")
        if _is_expired(conf.expires_at):
            raise CommerceError("CONFIRMATION_EXPIRED", "Order confirmation has expired")
        if not conf.requires_high_value_approval or conf.total_amount <= HIGH_VALUE_THRESHOLD:
            raise CommerceError("VALIDATION_ERROR", "Confirmation does not require high-value approval")
        if not isinstance(conf.items_snapshot, list) or len(conf.items_snapshot) == 0:
            raise CommerceError("CART_MODIFIED", "Confirmation is missing item snapshot; please preview again")

        restaurant, _, _, _ = self._revalidate_cart_against_confirmation(
            user_id, profile, conf, for_update=False
        )
        return {
            "confirmation_id": str(conf.id),
            "restaurant_id": conf.restaurant_id,
            "restaurant_name": restaurant.name,
            "delivery_address": conf.address_snapshot,
            "items": list(conf.items_snapshot),
            "subtotal": _money_str(conf.subtotal),
            "delivery_fee": _money_str(conf.delivery_fee),
            "platform_fee": _money_str(conf.platform_fee),
            "tax_amount": _money_str(conf.tax_amount),
            "total_amount": _money_str(conf.total_amount),
            "cart_hash": conf.cart_hash,
            "expires_at": conf.expires_at.isoformat(),
            "allergens_verified": False,
            "allergens_notice": ALLERGENS_NOTICE,
        }

    def issue_high_value_review_nonce(
        self,
        user_id: UUID,
        profile: UserProfile,
        confirmation_id: UUID,
    ) -> dict[str, Any]:
        """Explicit state-changing POST action: revalidate confirmation+cart and issue review nonce."""
        self._lock_user(user_id)
        conf = self.db.scalar(
            select(OrderConfirmation)
            .where(OrderConfirmation.id == confirmation_id, OrderConfirmation.user_id == user_id)
            .with_for_update()
        )
        if conf is None:
            raise CommerceError("NOT_FOUND", "Order confirmation not found")
        if conf.consumed_at is not None:
            raise CommerceError("CONFIRMATION_ALREADY_USED", "Order confirmation has already been used")
        if _is_expired(conf.expires_at):
            raise CommerceError("CONFIRMATION_EXPIRED", "Order confirmation has expired")
        if not conf.requires_high_value_approval or conf.total_amount <= HIGH_VALUE_THRESHOLD:
            raise CommerceError("VALIDATION_ERROR", "Confirmation does not require high-value approval")
        if not isinstance(conf.items_snapshot, list) or len(conf.items_snapshot) == 0:
            raise CommerceError("CART_MODIFIED", "Confirmation is missing item snapshot; please preview again")

        self._revalidate_cart_against_confirmation(user_id, profile, conf, for_update=True)

        review_nonce = generate_opaque_token()
        conf.review_nonce_hash = hash_token(review_nonce)
        conf.review_nonce_issued_at = utc_now()
        self.db.flush()

        return {
            "confirmation_id": str(conf.id),
            "human_approval_nonce": review_nonce,
            "total_amount": _money_str(conf.total_amount),
            "cart_hash": conf.cart_hash,
            "expires_at": conf.expires_at.isoformat(),
        }

    def approve_high_value(
        self,
        user_id: UUID,
        profile: UserProfile,
        confirmation_token: str,
        human_approval_nonce: str,
        acknowledged_total: str,
        acknowledged_cart_hash: str,
        human_consent: bool,
        *,
        verified_by_webauthn: bool = False,
    ) -> dict[str, Any]:
        """Issue separate second-approval token strictly outside MCP tool surface."""
        if human_consent is not True:
            raise CommerceError(
                "VALIDATION_ERROR",
                "Explicit human_consent=true is required for high-value approval",
            )

        self._lock_user(user_id)
        digest = hash_token(confirmation_token.strip())
        conf = self.db.scalar(
            select(OrderConfirmation)
            .where(OrderConfirmation.token_hash == digest)
            .with_for_update()
        )
        if conf is None or conf.user_id != user_id:
            raise CommerceError("NOT_FOUND", "Order confirmation not found")
        if conf.consumed_at is not None:
            raise CommerceError("CONFIRMATION_ALREADY_USED", "Order confirmation has already been used")
        if _is_expired(conf.expires_at):
            raise CommerceError("CONFIRMATION_EXPIRED", "Order confirmation has expired")
        if not conf.requires_high_value_approval or conf.total_amount <= HIGH_VALUE_THRESHOLD:
            raise CommerceError("VALIDATION_ERROR", "Confirmation does not require high-value approval")
        if not isinstance(conf.items_snapshot, list) or len(conf.items_snapshot) == 0:
            raise CommerceError("CART_MODIFIED", "Confirmation is missing item snapshot; please preview again")

        # Independently revalidate live cart, restaurant openness, prices, diet, and allergens
        self._revalidate_cart_against_confirmation(user_id, profile, conf, for_update=True)

        if not conf.review_nonce_hash or hash_token(human_approval_nonce.strip()) != conf.review_nonce_hash:
            raise CommerceError(
                "HIGH_VALUE_CONFIRMATION_REQUIRED",
                "Invalid or missing out-of-band human_approval_nonce from review endpoint",
            )
        if acknowledged_total.strip() != _money_str(conf.total_amount):
            raise CommerceError(
                "VALIDATION_ERROR",
                "acknowledged_total does not match the server-computed total_amount",
            )
        if acknowledged_cart_hash.strip() != conf.cart_hash:
            raise CommerceError(
                "CART_MODIFIED",
                "acknowledged_cart_hash does not match the previewed cart_hash",
            )

        existing = self.db.scalar(
            select(HighValueApproval)
            .where(HighValueApproval.confirmation_id == conf.id)
            .with_for_update()
        )
        if existing is not None:
            raise CommerceError(
                "CONFIRMATION_ALREADY_USED",
                "High-value approval has already been issued for this confirmation",
            )

        # Consume the review nonce immediately (single-use)
        conf.review_nonce_hash = None
        now = utc_now()
        plaintext_hv = generate_opaque_token()
        approval = HighValueApproval(
            user_id=user_id,
            confirmation_id=conf.id,
            cart_hash=conf.cart_hash,
            total_amount=conf.total_amount,
            token_hash=hash_token(plaintext_hv),
            verified_by_webauthn=verified_by_webauthn,
            created_at=now,
            expires_at=conf.expires_at,
        )
        self.db.add(approval)
        self.db.flush()

        return {
            "confirmation_id": str(conf.id),
            "high_value_approval_token": plaintext_hv,
            "total_amount": _money_str(conf.total_amount),
            "expires_at": approval.expires_at.isoformat(),
        }

    def place_order(
        self,
        user_id: UUID,
        profile: UserProfile,
        confirmation_token: str,
        idempotency_key: str,
        high_value_approval_token: str | None = None,
    ) -> dict[str, Any]:
        key = idempotency_key.strip()
        if not key or len(key) > 128:
            raise CommerceError("VALIDATION_ERROR", "idempotency_key must be 1..128 non-empty characters")

        self._lock_user(user_id)

        conf_digest = hash_token(confirmation_token.strip())
        hv_digest_for_fp = (
            hash_token(high_value_approval_token.strip())
            if high_value_approval_token and high_value_approval_token.strip()
            else None
        )
        request_fingerprint = _sha256_json(
            {
                "user_id": str(user_id),
                "confirmation_token_hash": conf_digest,
                "hv_token_hash": hv_digest_for_fp,
            }
        )

        # Idempotency check FIRST under user lock — validate request fingerprint!
        existing_order = self.db.scalar(
            select(Order)
            .options(joinedload(Order.items), joinedload(Order.transitions))
            .where(Order.user_id == user_id, Order.idempotency_key == key)
        )
        if existing_order is not None:
            if existing_order.idempotency_fingerprint != request_fingerprint:
                raise CommerceError(
                    "CONFLICT",
                    "idempotency_key was already used for a different order request",
                )
            return self._serialize_order(existing_order)

        conf = self.db.scalar(
            select(OrderConfirmation)
            .where(OrderConfirmation.token_hash == conf_digest)
            .with_for_update()
        )
        if conf is None or conf.user_id != user_id:
            raise CommerceError("CONFIRMATION_REQUIRED", "Invalid or unauthorized confirmation token")
        if conf.consumed_at is not None:
            raise CommerceError("CONFIRMATION_ALREADY_USED", "Confirmation token has already been used")
        if _is_expired(conf.expires_at):
            raise CommerceError("CONFIRMATION_EXPIRED", "Confirmation token has expired")
        if not isinstance(conf.items_snapshot, list) or len(conf.items_snapshot) == 0:
            raise CommerceError("CART_MODIFIED", "Confirmation is missing item snapshot; please preview again")

        # Verify delivery address still exists & belongs to authenticated user
        if conf.delivery_address_id is not None:
            addr_owner = self.db.scalar(
                select(DeliveryAddress.user_id).where(DeliveryAddress.id == conf.delivery_address_id)
            )
            if addr_owner != user_id:
                raise CommerceError("NOT_FOUND", "Delivery address is no longer available for this user")

        # Validate current cart matches previewed cart_hash
        cart = self.db.scalar(select(Cart).where(Cart.user_id == user_id).with_for_update())
        if cart is None or not cart.restaurant_id:
            raise CommerceError("CART_MODIFIED", "Cart is empty or was modified after preview")
        items = self._load_cart_items(cart)
        if not items or cart.restaurant_id != conf.restaurant_id:
            raise CommerceError("CART_MODIFIED", "Cart contents changed after preview")

        restaurant = self.db.get(Restaurant, conf.restaurant_id)
        if restaurant is None:
            raise CommerceError("NOT_FOUND", "Restaurant not found")
        if not restaurant.is_open:
            raise CommerceError("RESTAURANT_CLOSED", f"Restaurant '{restaurant.id}' is currently closed")

        item_caveats: dict[str, list[str]] = {}
        for dish, _ in items:
            item_caveats[dish.id] = _check_dish_policy(dish, profile)

        totals = _compute_totals(items)
        current_hash = _compute_cart_hash(restaurant.id, items, totals["total_amount"], conf.address_hash)
        if current_hash != conf.cart_hash:
            raise CommerceError("CART_MODIFIED", "Cart or prices changed since preview; please preview again")

        # High-value second approval check (> ₹2,000) BEFORE consuming any token
        hv_row: HighValueApproval | None = None
        if totals["total_amount"] > HIGH_VALUE_THRESHOLD:
            if not high_value_approval_token or not high_value_approval_token.strip():
                raise CommerceError(
                    "HIGH_VALUE_CONFIRMATION_REQUIRED",
                    "Orders above ₹2,000 require a separate high_value_approval_token",
                    {"high_value_approval_endpoint": "/api/orders/high-value-approval"},
                )
            hv_digest = hash_token(high_value_approval_token.strip())
            hv_row = self.db.scalar(
                select(HighValueApproval)
                .where(HighValueApproval.token_hash == hv_digest)
                .with_for_update()
            )
            if (
                hv_row is None
                or hv_row.user_id != user_id
                or hv_row.confirmation_id != conf.id
                or hv_row.cart_hash != conf.cart_hash
                or hv_row.total_amount != totals["total_amount"]
            ):
                raise CommerceError(
                    "HIGH_VALUE_CONFIRMATION_REQUIRED",
                    "Invalid or mismatched high_value_approval_token",
                )
            if hv_row.consumed_at is not None:
                raise CommerceError("CONFIRMATION_ALREADY_USED", "High-value approval token already used")
            if _is_expired(hv_row.expires_at):
                raise CommerceError("CONFIRMATION_EXPIRED", "High-value approval token has expired")

        # Atomic consume + order creation + immutable snapshots + initial PLACED transition + cart clear
        now = utc_now()
        conf.consumed_at = now
        if hv_row is not None:
            hv_row.consumed_at = now

        order = Order(
            user_id=user_id,
            restaurant_id=restaurant.id,
            restaurant_name=restaurant.name,
            delivery_address_id=conf.delivery_address_id,
            address_snapshot=conf.address_snapshot,
            status="PLACED",
            subtotal=totals["subtotal"],
            delivery_fee=totals["delivery_fee"],
            platform_fee=totals["platform_fee"],
            tax_amount=totals["tax_amount"],
            total_amount=totals["total_amount"],
            eta_minutes=conf.eta_minutes,
            idempotency_key=key,
            idempotency_fingerprint=request_fingerprint,
            confirmation_id=conf.id,
            created_at=now,
            updated_at=now,
        )
        self.db.add(order)
        self.db.flush()

        for dish, qty in items:
            unit_price = _q(Decimal(dish.price))
            self.db.add(
                OrderItem(
                    order_id=order.id,
                    dish_id=dish.id,
                    dish_name=dish.name,
                    veg_type=dish.veg_type,
                    jain_friendly=dish.jain_friendly,
                    spice_level=dish.spice_level,
                    allergens=list(dish.allergens),
                    caveats=item_caveats[dish.id],
                    unit_price=unit_price,
                    quantity=qty,
                    line_total=_q(unit_price * qty),
                )
            )

        self.db.add(
            OrderTransition(
                order_id=order.id,
                from_status=None,
                to_status="PLACED",
                reason="Order placed",
                occurred_at=now,
            )
        )

        self.db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
        cart.restaurant_id = None
        self.db.flush()

        loaded = self.db.scalar(
            select(Order)
            .options(joinedload(Order.items), joinedload(Order.transitions))
            .where(Order.id == order.id)
        )
        assert loaded is not None
        return self._serialize_order(loaded)

    def track_order(self, user_id: UUID, order_id: UUID) -> dict[str, Any]:
        order = self.db.scalar(
            select(Order)
            .options(joinedload(Order.items), joinedload(Order.transitions))
            .where(Order.id == order_id, Order.user_id == user_id)
        )
        if order is None:
            raise CommerceError("NOT_FOUND", "Order not found")
        return self._serialize_order(order)

    def list_orders(self, user_id: UUID, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        """Return a read-only, newest-first history page scoped to one authenticated user."""
        count = self.db.scalar(
            select(func.count(Order.id)).where(Order.user_id == user_id)
        ) or 0
        orders = list(
            self.db.scalars(
                select(Order)
                .options(joinedload(Order.items), joinedload(Order.transitions))
                .where(Order.user_id == user_id)
                .order_by(Order.created_at.desc(), Order.id.desc())
                .limit(limit)
                .offset(offset)
            ).unique()
        )
        return {
            "orders": [self._serialize_order(order) for order in orders],
            "pagination": {
                "limit": limit,
                "offset": offset,
                "count": len(orders),
                "total": count,
                "has_more": offset + len(orders) < count,
            },
        }

    def get_order_history_detail(self, user_id: UUID, order_id: UUID) -> dict[str, Any]:
        order = self.db.scalar(
            select(Order)
            .options(joinedload(Order.items), joinedload(Order.transitions))
            .where(Order.id == order_id, Order.user_id == user_id)
        )
        if order is None:
            raise CommerceError("NOT_FOUND", "Order not found")
        return self._serialize_order(order)

    def cancel_order(self, user_id: UUID, order_id: UUID, reason: str | None = None) -> dict[str, Any]:
        order = self.db.scalar(
            select(Order)
            .where(Order.id == order_id, Order.user_id == user_id)
            .with_for_update()
        )
        if order is None:
            raise CommerceError("NOT_FOUND", "Order not found")
        if order.status not in CANCELLABLE_STATUSES:
            raise CommerceError(
                "INVALID_STATE",
                f"Order cannot be cancelled in status '{order.status}'; allowed only in PLACED or ACCEPTED",
                {"current_status": order.status},
            )

        prev = order.status
        now = utc_now()
        order.status = "CANCELLED"
        order.updated_at = now
        self.db.add(
            OrderTransition(
                order_id=order.id,
                from_status=prev,
                to_status="CANCELLED",
                reason=reason or "Cancelled by user",
                occurred_at=now,
            )
        )
        self.db.flush()
        return self.track_order(user_id, order_id)

    def advance_order_status(self, user_id: UUID, order_id: UUID, reason: str | None = None) -> dict[str, Any]:
        """Deterministic simulator: advance order exactly one valid forward step."""
        order = self.db.scalar(
            select(Order)
            .where(Order.id == order_id, Order.user_id == user_id)
            .with_for_update()
        )
        if order is None:
            raise CommerceError("NOT_FOUND", "Order not found")

        next_status = NEXT_ORDER_STATUS.get(order.status)
        if next_status is None:
            raise CommerceError(
                "INVALID_STATE",
                f"Order in terminal status '{order.status}' cannot advance",
                {"current_status": order.status},
            )

        prev = order.status
        now = utc_now()
        order.status = next_status
        order.updated_at = now
        self.db.add(
            OrderTransition(
                order_id=order.id,
                from_status=prev,
                to_status=next_status,
                reason=reason or f"Simulated transition to {next_status}",
                occurred_at=now,
            )
        )
        self.db.flush()
        return self.track_order(user_id, order_id)
