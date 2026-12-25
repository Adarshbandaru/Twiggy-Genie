import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Dish, Restaurant
from app.schemas import DishSourceSchema, RestaurantSourceSchema
from app.seed import load_and_validate_catalog, seed_database


def test_source_validation_counts_and_relationships() -> None:
    restaurants, dishes = load_and_validate_catalog(settings.data_source_dir)
    assert len(restaurants) == 120
    assert len(dishes) == 3000
    assert len({r.id for r in restaurants}) == 120
    assert len({d.id for d in dishes}) == 3000
    rest_ids = {r.id for r in restaurants}
    assert all(d.restaurant_id in rest_ids for d in dishes)


def test_seed_is_idempotent(db_session: Session) -> None:
    with db_session.begin():
        first = seed_database(db_session)
    with db_session.begin():
        second = seed_database(db_session)
    assert first == {"restaurants": 120, "dishes": 3000}
    assert second == {"restaurants": 120, "dishes": 3000}

    rest_count = db_session.scalar(select(func.count()).select_from(Restaurant))
    dish_count = db_session.scalar(select(func.count()).select_from(Dish))
    assert rest_count == 120
    assert dish_count == 3000


def test_invalid_source_rejected(tmp_path: Path) -> None:
    (tmp_path / "restaurants.json").write_text(json.dumps([]), encoding="utf-8")
    (tmp_path / "dishes.json").write_text(json.dumps([]), encoding="utf-8")
    with pytest.raises(ValueError, match="Expected 120 restaurants"):
        load_and_validate_catalog(tmp_path)


def test_strict_source_schema_rejects_wrong_types() -> None:
    valid_restaurant = {
        "id": "R001",
        "name": "Test Kitchen",
        "city": "Bengaluru",
        "cuisine": "South Indian",
        "description": "Test desc.",
        "lat": 12.97,
        "lng": 77.59,
        "rating": 4.2,
        "open_hours": "10:00-23:00",
        "is_open": True,
        "price_band": 2,
    }
    # String coerced bool/int must be rejected under strict=True
    with pytest.raises(ValidationError):
        RestaurantSourceSchema.model_validate({**valid_restaurant, "is_open": "true"})
    with pytest.raises(ValidationError):
        RestaurantSourceSchema.model_validate({**valid_restaurant, "price_band": "2"})
    with pytest.raises(ValidationError):
        RestaurantSourceSchema.model_validate({**valid_restaurant, "extra_field": 1})

    valid_dish = {
        "id": "D0001",
        "restaurant_id": "R001",
        "name": "Idli",
        "veg_type": "veg",
        "jain_friendly": True,
        "spice_level": 1,
        "allergens": ["dairy"],
        "price": 120,
        "prep_minutes": 15,
        "rating": 4.3,
    }
    with pytest.raises(ValidationError):
        DishSourceSchema.model_validate({**valid_dish, "price": "120"})
    with pytest.raises(ValidationError):
        DishSourceSchema.model_validate({**valid_dish, "jain_friendly": 1})
    with pytest.raises(ValidationError):
        DishSourceSchema.model_validate({**valid_dish, "spice_level": "1"})


def test_seed_rollback_leaves_no_partial_writes(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    import app.seed as seed_mod

    # Ensure seeded baseline and close autobegin transaction
    with db_session.begin():
        seed_database(db_session)
    with db_session.begin():
        rest_before = db_session.scalar(select(func.count()).select_from(Restaurant))
        dish_before = db_session.scalar(select(func.count()).select_from(Dish))

    real_execute = db_session.execute
    call_count = 0

    def fail_on_second_execute(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise RuntimeError("simulated dish upsert failure")
        return real_execute(*args, **kwargs)

    monkeypatch.setattr(db_session, "execute", fail_on_second_execute)
    with pytest.raises(RuntimeError, match="simulated dish upsert failure"):
        with db_session.begin():
            seed_database(db_session)

    # Restore real execute and confirm DB remains consistent with zero partial writes
    monkeypatch.setattr(db_session, "execute", real_execute)
    assert db_session.scalar(select(func.count()).select_from(Restaurant)) == rest_before
    assert db_session.scalar(select(func.count()).select_from(Dish)) == dish_before
    assert seed_mod.EXPECTED_RESTAURANT_COUNT == 120
