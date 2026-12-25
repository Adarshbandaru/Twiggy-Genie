"""Deterministic, read-only SQLAlchemy repositories keyed by immutable IDs."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.caveats import POSSIBLE_UNLISTED_GLUTEN_IDS, STRICT_JAIN_REVIEW_PEANUT_IDS
from app.models import Dish, Restaurant
from app.schemas import ALLOWED_ALLERGENS, ALLOWED_DIETS


class RestaurantRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, restaurant_id: str) -> Restaurant | None:
        return self.db.get(Restaurant, restaurant_id)

    def list_restaurants(
        self,
        *,
        city: str | None = None,
        cuisine: str | None = None,
        open_only: bool = False,
        max_price_band: int | None = None,
        limit: int = 50,
    ) -> list[Restaurant]:
        stmt = select(Restaurant)
        if city is not None:
            stmt = stmt.where(Restaurant.city == city)
        if cuisine is not None:
            stmt = stmt.where(Restaurant.cuisine == cuisine)
        if open_only:
            stmt = stmt.where(Restaurant.is_open.is_(True))
        if max_price_band is not None:
            stmt = stmt.where(Restaurant.price_band <= max_price_band)
        stmt = stmt.order_by(Restaurant.rating.desc(), Restaurant.id.asc()).limit(limit)
        return list(self.db.scalars(stmt))

    def count(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(Restaurant)) or 0)


class DishRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, dish_id: str) -> Dish | None:
        """Lookup strictly by immutable dish.id (never by dish name)."""
        return self.db.get(Dish, dish_id)

    def list_by_restaurant(
        self,
        restaurant_id: str,
        *,
        diet: str | None = None,
        exclude_allergens: set[str] | None = None,
        max_price: int | None = None,
        min_spice: int | None = None,
        max_spice: int | None = None,
    ) -> list[Dish]:
        """List dishes for a restaurant with fail-closed diet and allergen filtering.

        Diet semantics:
        - "veg": veg_type == "veg"
        - "jain": veg_type == "veg" AND jain_friendly == True, excluding
          STRICT_JAIN_REVIEW_PEANUT_IDS (Peanut Chikki caveat)
        - "eggetarian": veg_type in ("veg", "egg")
        - "nonveg": all veg_type values allowed
        Any other non-None diet raises ValueError.

        Allergen semantics (fail-closed):
        When exclude_allergens is non-empty:
        - Unknown allergen filter values raise ValueError.
        - Dishes with empty/non-list/unknown allergen metadata are excluded because
          empty arrays are NOT independently verified allergen-free.
        - Dishes matching any excluded allergen are excluded.
        - If "gluten" is excluded, POSSIBLE_UNLISTED_GLUTEN_IDS (Bhel Puri) are excluded.
        """
        stmt = select(Dish).where(Dish.restaurant_id == restaurant_id)

        if diet is not None:
            if diet not in ALLOWED_DIETS:
                raise ValueError(f"Unsupported diet: {diet!r}. Allowed: {sorted(ALLOWED_DIETS)}")
            if diet == "veg":
                stmt = stmt.where(Dish.veg_type == "veg")
            elif diet == "jain":
                stmt = stmt.where(
                    Dish.veg_type == "veg",
                    Dish.jain_friendly.is_(True),
                    Dish.id.not_in(STRICT_JAIN_REVIEW_PEANUT_IDS),
                )
            elif diet == "eggetarian":
                stmt = stmt.where(Dish.veg_type.in_(("veg", "egg")))
            # "nonveg" allows all veg_type values intentionally.

        if max_price is not None:
            stmt = stmt.where(Dish.price <= max_price)
        if min_spice is not None:
            stmt = stmt.where(Dish.spice_level >= min_spice)
        if max_spice is not None:
            stmt = stmt.where(Dish.spice_level <= max_spice)
        stmt = stmt.order_by(Dish.id.asc())

        dishes = list(self.db.scalars(stmt))

        if exclude_allergens:
            unknown_requested = exclude_allergens - ALLOWED_ALLERGENS
            if unknown_requested:
                raise ValueError(
                    f"Unsupported allergen filter(s): {sorted(unknown_requested)}"
                )
            gluten_restricted = "gluten" in exclude_allergens
            filtered: list[Dish] = []
            for dish in dishes:
                declared = dish.allergens
                # Fail closed on missing, empty, non-list, or unknown allergen metadata.
                if not isinstance(declared, list) or len(declared) == 0:
                    continue
                declared_set = set(declared)
                if not declared_set.issubset(ALLOWED_ALLERGENS):
                    continue
                if declared_set & exclude_allergens:
                    continue
                if gluten_restricted and dish.id in POSSIBLE_UNLISTED_GLUTEN_IDS:
                    continue
                filtered.append(dish)
            return filtered

        return dishes

    def count(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(Dish)) or 0)
