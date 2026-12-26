"""Read-only catalog service layer with preserved dietary/allergen caveats."""

from __future__ import annotations

from typing import Any
import math
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.caveats import POSSIBLE_UNLISTED_GLUTEN_IDS, STRICT_JAIN_REVIEW_PEANUT_IDS, caveats_for_dish_id
from app.models import DeliveryAddress, Dish, Restaurant
from app.repositories import DishRepository, RestaurantRepository
from app.schemas import ALLOWED_ALLERGENS, ALLOWED_DIETS, DishDTO, RestaurantDTO


def _to_restaurant_dto(restaurant: Restaurant) -> RestaurantDTO:
    return RestaurantDTO(
        id=restaurant.id,
        name=restaurant.name,
        city=restaurant.city,
        cuisine=restaurant.cuisine,
        untrusted_description=restaurant.description,
        lat=restaurant.lat,
        lng=restaurant.lng,
        rating=restaurant.rating,
        open_hours=restaurant.open_hours,
        is_open=restaurant.is_open,
        price_band=restaurant.price_band,
    )


def _to_dish_dto(dish: Dish) -> DishDTO:
    return DishDTO(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,  # type: ignore[arg-type]
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=list(dish.allergens),
        caveats=caveats_for_dish_id(dish.id),
        price=dish.price,
        prep_minutes=dish.prep_minutes,
        rating=dish.rating,
    )


class CatalogService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.restaurants = RestaurantRepository(db)
        self.dishes = DishRepository(db)

    @staticmethod
    def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        r = 6371.0
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlambda = math.radians(lng2 - lng1)
        a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
        return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    def browse_restaurants(
        self,
        *,
        city: str | None = None,
        cuisine: str | None = None,
        open_only: bool = True,
        max_price_band: int | None = None,
        min_rating: float | None = None,
        max_eta_minutes: int | None = None,
        max_dish_price: int | None = None,
        spice: str | None = None,
        query: str | None = None,
        sort_by: str = "rating",
        address: DeliveryAddress | None = None,
        diet: str | None = None,
        exclude_allergens: set[str] | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Server-backed restaurant discovery with genuine ETA, rating, dish price, and spice filters."""
        all_rows = self.restaurants.list_restaurants(
            city=city,
            cuisine=cuisine,
            open_only=open_only,
            max_price_band=max_price_band,
            limit=120,
        )
        q_norm = query.strip().lower() if query else ""
        results: list[dict[str, Any]] = []

        for r in all_rows:
            if min_rating is not None and r.rating < min_rating:
                continue
            if q_norm and not (
                q_norm in r.name.lower() or q_norm in r.cuisine.lower() or q_norm in r.id.lower()
            ):
                continue

            eligible_dishes = self.dishes.list_by_restaurant(
                r.id,
                diet=diet,
                exclude_allergens=exclude_allergens if exclude_allergens else None,
            )
            if not eligible_dishes:
                continue

            if max_dish_price is not None and not any(d.price <= max_dish_price for d in eligible_dishes):
                continue
            if spice == "mild" and not any(d.spice_level <= 2 for d in eligible_dishes):
                continue
            if spice == "spicy" and not any(d.spice_level >= 3 for d in eligible_dishes):
                continue

            min_prep = min(d.prep_minutes for d in eligible_dishes)
            if address is not None:
                dist_km = self._haversine_km(r.lat, r.lng, address.lat, address.lng)
                travel = max(5, round(dist_km * 3))
            else:
                travel = 15
            eta_minutes = min_prep + travel

            if max_eta_minutes is not None and eta_minutes > max_eta_minutes:
                continue

            dto = _to_restaurant_dto(r).model_dump()
            dto["eta_minutes"] = eta_minutes
            dto["min_dish_price"] = min(d.price for d in eligible_dishes)
            results.append(dto)

        if sort_by == "eta":
            results.sort(key=lambda x: (x["eta_minutes"], -x["rating"], x["id"]))
        elif sort_by == "price_asc":
            results.sort(key=lambda x: (x["price_band"], x["min_dish_price"], -x["rating"], x["id"]))
        elif sort_by == "price_desc":
            results.sort(key=lambda x: (-x["price_band"], -x["rating"], x["id"]))
        elif sort_by == "name_asc":
            results.sort(key=lambda x: (x["name"].lower(), x["id"]))
        else:
            results.sort(key=lambda x: (-x["rating"], x["id"]))

        return results[:limit]

    def get_menu_with_exclusions(
        self,
        restaurant_id: str,
        *,
        diet: str | None = None,
        exclude_allergens: set[str] | None = None,
    ) -> tuple[list[DishDTO], list[dict[str, Any]]]:
        """Return (eligible_dishes, excluded_dishes_with_reasons) using authoritative server policy."""
        if diet is not None and diet not in ALLOWED_DIETS:
            raise ValueError(f"Unsupported diet: {diet!r}")
        restricted = set(exclude_allergens or set())
        if restricted - ALLOWED_ALLERGENS:
            raise ValueError(f"Unsupported allergen(s): {sorted(restricted - ALLOWED_ALLERGENS)}")

        all_dishes = list(
            self.db.scalars(
                select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id.asc())
            )
        )
        eligible: list[DishDTO] = []
        excluded: list[dict[str, Any]] = []
        gluten_restricted = "gluten" in restricted

        for dish in all_dishes:
            reasons: list[str] = []
            if diet == "veg" and dish.veg_type != "veg":
                reasons.append(f"Contains {dish.veg_type} (excluded by vegetarian preference)")
            elif diet == "jain":
                if dish.veg_type != "veg" or not dish.jain_friendly:
                    reasons.append("Does not satisfy Jain dietary rules")
                elif dish.id in STRICT_JAIN_REVIEW_PEANUT_IDS:
                    reasons.append("Jain caveat: peanut review required")
            elif diet == "eggetarian" and dish.veg_type not in ("veg", "egg"):
                reasons.append("Contains non-eggetarian ingredients")

            if restricted:
                declared = dish.allergens
                if not isinstance(declared, list) or len(declared) == 0:
                    reasons.append("Unverified allergen metadata (empty list; excluded conservatively)")
                else:
                    declared_set = set(declared)
                    if not declared_set.issubset(ALLOWED_ALLERGENS):
                        reasons.append("Unknown allergen metadata (excluded conservatively)")
                    else:
                        overlap = sorted(declared_set & restricted)
                        if overlap:
                            reasons.append(f"Contains restricted allergen(s): {', '.join(overlap)}")
                        elif gluten_restricted and dish.id in POSSIBLE_UNLISTED_GLUTEN_IDS:
                            reasons.append("Excluded under gluten restriction (possible unlisted gluten)")

            if reasons:
                excluded.append(
                    {
                        "dish_id": dish.id,
                        "dish_name": dish.name,
                        "veg_type": dish.veg_type,
                        "price": dish.price,
                        "reasons": reasons,
                    }
                )
            else:
                eligible.append(_to_dish_dto(dish))

        return eligible, excluded

    def get_restaurant(self, restaurant_id: str) -> RestaurantDTO | None:
        restaurant = self.restaurants.get_by_id(restaurant_id)
        return _to_restaurant_dto(restaurant) if restaurant else None

    def find_restaurants(
        self,
        *,
        city: str | None = None,
        cuisine: str | None = None,
        open_only: bool = False,
        max_price_band: int | None = None,
        limit: int = 50,
    ) -> list[RestaurantDTO]:
        rows = self.restaurants.list_restaurants(
            city=city,
            cuisine=cuisine,
            open_only=open_only,
            max_price_band=max_price_band,
            limit=limit,
        )
        return [_to_restaurant_dto(r) for r in rows]

    def get_dish(self, dish_id: str) -> DishDTO | None:
        dish = self.dishes.get_by_id(dish_id)
        return _to_dish_dto(dish) if dish else None

    def get_menu(
        self,
        restaurant_id: str,
        *,
        diet: str | None = None,
        exclude_allergens: set[str] | None = None,
        max_price: int | None = None,
        min_spice: int | None = None,
        max_spice: int | None = None,
    ) -> list[DishDTO]:
        rows = self.dishes.list_by_restaurant(
            restaurant_id,
            diet=diet,
            exclude_allergens=exclude_allergens,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
        )
        return [_to_dish_dto(d) for d in rows]
