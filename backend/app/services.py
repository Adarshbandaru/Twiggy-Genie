"""Read-only catalog service layer with preserved dietary/allergen caveats."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.caveats import caveats_for_dish_id
from app.models import Dish, Restaurant
from app.repositories import DishRepository, RestaurantRepository
from app.schemas import DishDTO, RestaurantDTO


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
        self.restaurants = RestaurantRepository(db)
        self.dishes = DishRepository(db)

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
