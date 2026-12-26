"""Regression tests for REST cart management (/api/cart) and exact 8-tool MCP contract."""

from __future__ import annotations

from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.auth import authenticate_bearer_token
from app.commerce import CommerceError, CommerceService, DELIVERY_FEE, PLATFORM_FEE, TAX_RATE
from app.config import settings
from app.db import get_db
from app.main import create_app
from app.mcp_server import create_mcp_server
from app.models import Dish, Restaurant
from app.seed import seed_database


def _assert_safe_test_db(app_db_name: str | None, test_db_name: str) -> None:
    if not test_db_name.endswith("_test"):
        raise RuntimeError(f"Refusing non-test DB: {test_db_name!r}")
    if app_db_name and test_db_name == app_db_name:
        raise RuntimeError(f"Refusing app DB: {test_db_name!r}")


@pytest.fixture(scope="module")
def cart_env() -> Generator[dict[str, object], None, None]:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_cart_{uuid4().hex[:12]}_test"
    _assert_safe_test_db(app_url.database, disposable_db)

    admin_url = app_url.set(database="postgres")
    test_url = app_url.set(database=disposable_db)
    test_url_str = test_url.render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    test_engine = None
    created = False

    try:
        with admin_engine.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{disposable_db}"'))
            created = True

        ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
        cfg = Config(str(ini_path))
        cfg.set_main_option("sqlalchemy.url", test_url_str)
        command.upgrade(cfg, "head")

        test_engine = create_engine(test_url, future=True)
        test_sm = sessionmaker(bind=test_engine, autocommit=False, autoflush=False, future=True)

        with test_sm.begin() as db:
            seed_database(db)

        test_app = create_app(db_session_factory=test_sm)

        def _override_get_db() -> Generator[Session, None, None]:
            db = test_sm()
            try:
                yield db
            finally:
                db.close()

        test_app.dependency_overrides[get_db] = _override_get_db
        with TestClient(test_app) as client:
            yield {"sm": test_sm, "client": client}
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


def _create_user_and_address(client: TestClient, *, city: str = "Bengaluru", diet: str = "nonveg") -> str:
    tok_res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": [], "city": city, "budget": 5000},
    )
    assert tok_res.status_code == 200
    token = tok_res.json()["token"]
    addr_res = client.post(
        "/api/addresses",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "label": "Home",
            "address_line": "42 MG Road, Bengaluru",
            "city": city,
            "lat": 12.9716,
            "lng": 77.5946,
            "is_default": True,
        },
    )
    assert addr_res.status_code == 201
    return token


def _find_open_restaurant_with_two_dishes(sm: sessionmaker, city: str = "Bengaluru") -> tuple[str, list[Dish]]:
    with sm() as db:
        restaurants = list(
            db.scalars(
                select(Restaurant).where(Restaurant.city == city, Restaurant.is_open.is_(True))
            )
        )
        for r in restaurants:
            dishes = list(db.scalars(select(Dish).where(Dish.restaurant_id == r.id).order_by(Dish.id.asc())))
            if len(dishes) >= 2:
                return r.id, dishes[:2]
    raise AssertionError(f"No open restaurant with 2+ dishes found in {city}")


def _find_second_open_restaurant_dish(sm: sessionmaker, exclude_rid: str, city: str = "Bengaluru") -> Dish:
    with sm() as db:
        r = db.scalar(
            select(Restaurant).where(
                Restaurant.city == city,
                Restaurant.is_open.is_(True),
                Restaurant.id != exclude_rid,
            )
        )
        assert r is not None
        dish = db.scalar(select(Dish).where(Dish.restaurant_id == r.id).order_by(Dish.id.asc()))
        assert dish is not None
        return dish


def _expected_total(subtotal: Decimal) -> tuple[str, str, str]:
    tax = (subtotal * TAX_RATE).quantize(Decimal("0.01"))
    total = (subtotal + DELIVERY_FEE + PLATFORM_FEE + tax).quantize(Decimal("0.01"))
    return f"{subtotal:.2f}", f"{tax:.2f}", f"{total:.2f}"


def test_cart_full_lifecycle_totals_and_stale_preview(cart_env: dict[str, object]) -> None:
    sm: sessionmaker = cart_env["sm"]  # type: ignore[assignment]
    client: TestClient = cart_env["client"]  # type: ignore[assignment]

    token_a = _create_user_and_address(client)
    token_b = _create_user_and_address(client)
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    rid, (d1, d2) = _find_open_restaurant_with_two_dishes(sm)
    other_dish = _find_second_open_restaurant_dish(sm, rid)

    # Unauthenticated requests rejected
    assert client.get("/api/cart").status_code == 401
    assert client.patch(f"/api/cart/items/{d1.id}", json={"quantity": 1}).status_code == 401
    assert client.delete(f"/api/cart/items/{d1.id}").status_code == 401
    assert client.delete("/api/cart").status_code == 401

    # Add two different dishes via CommerceService (same path as MCP add_to_cart)
    with sm.begin() as db:
        auth_a = authenticate_bearer_token(token_a, db)
        svc = CommerceService(db)
        svc.add_to_cart(auth_a.user_id, auth_a.profile, d1.id, 1)
        svc.add_to_cart(auth_a.user_id, auth_a.profile, d2.id, 2)

    # Verify totals via GET /api/cart
    res = client.get("/api/cart", headers=headers_a)
    assert res.status_code == 200
    body = res.json()
    assert body["restaurant_id"] == rid
    assert len(body["items"]) == 2
    sub, tax, tot = _expected_total(Decimal(d1.price) * 1 + Decimal(d2.price) * 2)
    assert (body["subtotal"], body["tax_amount"], body["total_amount"]) == (sub, tax, tot)

    # Cross-user isolation: User B cannot modify or remove User A's item
    assert client.patch(f"/api/cart/items/{d1.id}", headers=headers_b, json={"quantity": 5}).status_code == 404
    assert client.delete(f"/api/cart/items/{d1.id}", headers=headers_b).status_code == 404

    # Validation bounds: negative, >25, invalid dish_id
    assert client.patch(f"/api/cart/items/{d1.id}", headers=headers_a, json={"quantity": -1}).status_code == 422
    assert client.patch(f"/api/cart/items/{d1.id}", headers=headers_a, json={"quantity": 26}).status_code == 422
    assert client.patch("/api/cart/items/bad", headers=headers_a, json={"quantity": 1}).status_code == 422
    assert client.delete("/api/cart/items/bad", headers=headers_a).status_code == 422

    # Increase quantity of d1 to 3
    res = client.patch(f"/api/cart/items/{d1.id}", headers=headers_a, json={"quantity": 3})
    assert res.status_code == 200
    body = res.json()
    sub, tax, tot = _expected_total(Decimal(d1.price) * 3 + Decimal(d2.price) * 2)
    assert (body["subtotal"], body["tax_amount"], body["total_amount"]) == (sub, tax, tot)

    # Decrease quantity of d1 to 1
    res = client.patch(f"/api/cart/items/{d1.id}", headers=headers_a, json={"quantity": 1})
    assert res.status_code == 200
    body = res.json()
    sub, tax, tot = _expected_total(Decimal(d1.price) * 1 + Decimal(d2.price) * 2)
    assert (body["subtotal"], body["tax_amount"], body["total_amount"]) == (sub, tax, tot)

    # Create preview, then remove d1 -> stale confirmation token MUST be rejected with CART_MODIFIED
    with sm.begin() as db:
        auth_a = authenticate_bearer_token(token_a, db)
        preview = CommerceService(db).preview_order(auth_a.user_id, auth_a.profile)
        stale_conf_token = preview["confirmation_token"]

    res = client.delete(f"/api/cart/items/{d1.id}", headers=headers_a)
    assert res.status_code == 200
    body = res.json()
    assert [i["dish_id"] for i in body["items"]] == [d2.id]
    sub, tax, tot = _expected_total(Decimal(d2.price) * 2)
    assert (body["subtotal"], body["tax_amount"], body["total_amount"]) == (sub, tax, tot)

    with sm.begin() as db:
        auth_a = authenticate_bearer_token(token_a, db)
        with pytest.raises(CommerceError) as exc_info:
            CommerceService(db).place_order(
                auth_a.user_id,
                auth_a.profile,
                stale_conf_token,
                f"stale-{uuid4().hex}",
            )
        assert exc_info.value.code == "CART_MODIFIED"

    # Setting quantity=0 removes the final item and empties cart cleanly
    res = client.patch(f"/api/cart/items/{d2.id}", headers=headers_a, json={"quantity": 0})
    assert res.status_code == 200
    body = res.json()
    assert body["items"] == []
    assert body["restaurant_id"] is None
    assert (body["subtotal"], body["delivery_fee"], body["platform_fee"], body["tax_amount"], body["total_amount"]) == (
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
    )

    # Re-add item from a DIFFERENT restaurant works cleanly after cart is empty
    with sm.begin() as db:
        auth_a = authenticate_bearer_token(token_a, db)
        after = CommerceService(db).add_to_cart(auth_a.user_id, auth_a.profile, other_dish.id, 1)
        assert after["restaurant_id"] == other_dish.restaurant_id
        assert [i["dish_id"] for i in after["items"]] == [other_dish.id]

    # DELETE /api/cart clears the entire cart
    res = client.delete("/api/cart", headers=headers_a)
    assert res.status_code == 200
    body = res.json()
    assert body["items"] == []
    assert body["restaurant_id"] is None
    assert body["total_amount"] == "0.00"


def test_mcp_tool_count_unchanged() -> None:
    mcp_srv = create_mcp_server()
    tool_names = {t.name for t in mcp_srv._tool_manager.list_tools()}  # type: ignore[attr-defined]
    assert tool_names == {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }
