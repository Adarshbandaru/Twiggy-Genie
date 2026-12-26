"""Idempotent catalog ingestion from immutable source JSON files.

Usage:
    python -m app.seed
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import Dish, Restaurant
from app.schemas import DishSourceSchema, RestaurantSourceSchema

logger = logging.getLogger(__name__)

EXPECTED_RESTAURANT_COUNT = 120
EXPECTED_DISH_COUNT = 3000


def load_and_validate_catalog(
    source_dir: Path,
) -> tuple[list[RestaurantSourceSchema], list[DishSourceSchema]]:
    restaurants_path = source_dir / "restaurants.json"
    dishes_path = source_dir / "dishes.json"

    if not restaurants_path.is_file() or not dishes_path.is_file():
        raise FileNotFoundError(f"Source JSON files not found in {source_dir}")

    raw_restaurants: list[dict[str, Any]] = json.loads(restaurants_path.read_text(encoding="utf-8"))
    raw_dishes: list[dict[str, Any]] = json.loads(dishes_path.read_text(encoding="utf-8"))

    if len(raw_restaurants) != EXPECTED_RESTAURANT_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_RESTAURANT_COUNT} restaurants, found {len(raw_restaurants)}"
        )
    if len(raw_dishes) != EXPECTED_DISH_COUNT:
        raise ValueError(f"Expected {EXPECTED_DISH_COUNT} dishes, found {len(raw_dishes)}")

    restaurants = [RestaurantSourceSchema.model_validate(item) for item in raw_restaurants]
    dishes = [DishSourceSchema.model_validate(item) for item in raw_dishes]

    restaurant_ids = [r.id for r in restaurants]
    if len(restaurant_ids) != len(set(restaurant_ids)):
        raise ValueError("Duplicate restaurant IDs detected in source data")
    restaurant_id_set = set(restaurant_ids)

    dish_ids = [d.id for d in dishes]
    if len(dish_ids) != len(set(dish_ids)):
        raise ValueError("Duplicate dish IDs detected in source data")

    orphan_fks = [d.id for d in dishes if d.restaurant_id not in restaurant_id_set]
    if orphan_fks:
        raise ValueError(f"Orphan dish restaurant_id reference(s): {orphan_fks[:10]}")

    return restaurants, dishes


def seed_database(db: Session, source_dir: Path | None = None) -> dict[str, int]:
    """Validate source JSON and idempotently upsert all restaurants and dishes.

    Transaction ownership: caller owns commit/rollback boundaries. This function executes
    both upserts and flushes within the caller's active transaction so any failure rolls
    back cleanly without partial writes.
    """
    resolved_dir = source_dir or settings.data_source_dir
    restaurants, dishes = load_and_validate_catalog(resolved_dir)

    restaurant_rows = [r.model_dump() for r in restaurants]
    rest_stmt = insert(Restaurant).values(restaurant_rows)
    rest_stmt = rest_stmt.on_conflict_do_update(
        index_elements=[Restaurant.id],
        set_={
            "name": rest_stmt.excluded.name,
            "city": rest_stmt.excluded.city,
            "cuisine": rest_stmt.excluded.cuisine,
            "description": rest_stmt.excluded.description,
            "lat": rest_stmt.excluded.lat,
            "lng": rest_stmt.excluded.lng,
            "rating": rest_stmt.excluded.rating,
            "open_hours": rest_stmt.excluded.open_hours,
            "is_open": rest_stmt.excluded.is_open,
            "price_band": rest_stmt.excluded.price_band,
        },
    )
    db.execute(rest_stmt)

    dish_rows = [d.model_dump() for d in dishes]
    dish_stmt = insert(Dish).values(dish_rows)
    dish_stmt = dish_stmt.on_conflict_do_update(
        index_elements=[Dish.id],
        set_={
            "restaurant_id": dish_stmt.excluded.restaurant_id,
            "name": dish_stmt.excluded.name,
            "veg_type": dish_stmt.excluded.veg_type,
            "jain_friendly": dish_stmt.excluded.jain_friendly,
            "spice_level": dish_stmt.excluded.spice_level,
            "allergens": dish_stmt.excluded.allergens,
            "price": dish_stmt.excluded.price,
            "prep_minutes": dish_stmt.excluded.prep_minutes,
            "rating": dish_stmt.excluded.rating,
        },
    )
    db.execute(dish_stmt)
    db.flush()

    return {"restaurants": len(restaurant_rows), "dishes": len(dish_rows)}


def get_catalog_counts(db: Session) -> dict[str, int]:
    """Return current restaurant and dish row counts without mutating data."""
    rest_count = int(db.scalar(select(func.count()).select_from(Restaurant)) or 0)
    dish_count = int(db.scalar(select(func.count()).select_from(Dish)) or 0)
    return {"restaurants": rest_count, "dishes": dish_count}


def ensure_catalog_seeded(db: Session, source_dir: Path | None = None) -> dict[str, int | str]:
    """Controlled idempotent catalog initialization safe for production restarts.

    - Already complete (120 restaurants, 3,000 dishes): skip writes completely.
    - Empty (0, 0): seed once from immutable source JSON and verify exact counts.
    - Partial/unexpected counts: fail closed instead of silently masking corruption.

    Only touches catalog tables (restaurants, dishes); never modifies users, sessions,
    carts, confirmations, approvals, or orders.
    """
    counts = get_catalog_counts(db)
    if counts["restaurants"] == EXPECTED_RESTAURANT_COUNT and counts["dishes"] == EXPECTED_DISH_COUNT:
        return {**counts, "action": "skipped"}

    if counts["restaurants"] == 0 and counts["dishes"] == 0:
        seed_database(db, source_dir=source_dir)
        verified = get_catalog_counts(db)
        if verified["restaurants"] != EXPECTED_RESTAURANT_COUNT or verified["dishes"] != EXPECTED_DISH_COUNT:
            raise RuntimeError(
                f"Catalog verification failed after seeding: expected "
                f"({EXPECTED_RESTAURANT_COUNT}, {EXPECTED_DISH_COUNT}), got {verified}"
            )
        return {**verified, "action": "seeded"}

    raise RuntimeError(
        f"Unexpected partial catalog state: {counts}. Refusing automatic overwrite; "
        f"expected (0, 0) or ({EXPECTED_RESTAURANT_COUNT}, {EXPECTED_DISH_COUNT})."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed immutable Twiggy Genie catalog.")
    parser.add_argument(
        "--ensure-only",
        action="store_true",
        help="Seed only when catalog is empty; skip when 120/3000 already present; fail on partial state.",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)
    with SessionLocal.begin() as db:
        if args.ensure_only:
            result = ensure_catalog_seeded(db)
            logger.info("Catalog ensure complete: %s", result)
        else:
            counts = seed_database(db)
            logger.info("Seed complete: %s", counts)


if __name__ == "__main__":
    main()
