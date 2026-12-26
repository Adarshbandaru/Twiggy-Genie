"""Focused regression tests for guest catalog, Explore filters, exclusions, chat persistence, and MCP token regen."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.db import get_db
from app.main import create_app
from app.models import ChatConversation, ChatMessageRecord, Dish
from app.seed import seed_database


def _assert_safe_test_db(app_db_name: str | None, test_db_name: str) -> None:
    if not test_db_name.endswith("_test"):
        raise RuntimeError(f"Refusing non-test DB: {test_db_name!r}")
    if app_db_name and test_db_name == app_db_name:
        raise RuntimeError(f"Refusing app DB: {test_db_name!r}")


@pytest.fixture(scope="module")
def ux_env() -> Generator[dict[str, object], None, None]:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_ux_{uuid4().hex[:12]}_test"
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

        def _make_client() -> TestClient:
            app_inst = create_app(db_session_factory=test_sm)
            app_inst.dependency_overrides[get_db] = _override_get_db
            return TestClient(app_inst)

        test_app.dependency_overrides[get_db] = _override_get_db
        with TestClient(test_app) as client:
            yield {"sm": test_sm, "client": client, "make_client": _make_client}
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


def _register_browser_user(client: TestClient, *, diet: str = "veg", allergens: list[str] | None = None) -> tuple[str, str, dict[str, str]]:
    email = f"ux_{uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/auth/register",
        headers={"Origin": "http://localhost:5180"},
        json={
            "email": email,
            "password": "StrongPassword!2026",
            "diet": diet,
            "allergens": allergens or [],
            "city": "Bengaluru",
            "budget": 1500,
        },
    )
    assert res.status_code == 201
    body = res.json()
    return body["user_id"], body["mcp_token"], {
        "Origin": "http://localhost:5180",
        "X-CSRF-Token": body["csrf_token"],
    }


def test_guest_catalog_and_server_explore_filters(ux_env: dict[str, object]) -> None:
    client: TestClient = ux_env["client"]  # type: ignore[assignment]

    # Guest can browse restaurants & menus, but protected commerce endpoints fail closed
    guest_list = client.get("/api/catalog/restaurants?city=Bengaluru")
    assert guest_list.status_code == 200
    assert guest_list.json()["count"] > 0

    assert client.get("/api/cart").status_code == 401
    assert client.get("/api/orders").status_code == 403
    assert client.get("/api/chat/conversations/latest").status_code == 403

    # Server-backed filters: Within 30 min, Rated 4+, Under ₹200, Mild, Spicy
    fast = client.get("/api/catalog/restaurants?city=Bengaluru&max_eta_minutes=30&min_rating=4.0")
    assert fast.status_code == 200
    for r in fast.json()["restaurants"]:
        assert r["eta_minutes"] <= 30
        assert r["rating"] >= 4.0

    cheap = client.get("/api/catalog/restaurants?city=Bengaluru&max_dish_price=200&spice=mild")
    assert cheap.status_code == 200
    for r in cheap.json()["restaurants"]:
        assert r["min_dish_price"] <= 200


def test_excluded_dish_transparency_uses_fail_closed_policy(ux_env: dict[str, object]) -> None:
    sm: sessionmaker = ux_env["sm"]  # type: ignore[assignment]
    client: TestClient = ux_env["client"]  # type: ignore[assignment]

    # Find a restaurant that has both nonveg or allergen-tagged dishes
    with sm() as db:
        dish = db.scalar(select(Dish).where(Dish.veg_type == "nonveg").limit(1))
        assert dish is not None
        rid = dish.restaurant_id

    # Register a veg + gluten-restricted user in separate client (isolated cookie jar)
    make_client = ux_env["make_client"]  # type: ignore[assignment]
    with make_client() as veg_client:  # type: ignore[misc]
        _register_browser_user(veg_client, diet="veg", allergens=["gluten"])
        menu_res = veg_client.get(f"/api/catalog/restaurants/{rid}/menu")
        assert menu_res.status_code == 200
        body = menu_res.json()
        assert body["applied_diet"] == "veg"
        assert body["excluded_count"] > 0
        assert len(body["excluded_dishes"]) == body["excluded_count"]
        # Eligible dishes must all be veg and non-empty allergens without gluten
        for d in body["dishes"]:
            assert d["veg_type"] == "veg"
            assert len(d["allergens"]) > 0
            assert "gluten" not in d["allergens"]


def test_conversation_persistence_isolation_and_mcp_token_regen(ux_env: dict[str, object]) -> None:
    sm: sessionmaker = ux_env["sm"]  # type: ignore[assignment]
    make_client = ux_env["make_client"]  # type: ignore[assignment]

    with make_client() as client_a, make_client() as client_b:  # type: ignore[misc]
        uid_a, tok_a, csrf_a = _register_browser_user(client_a)
        _register_browser_user(client_b)

        # Seed a persisted conversation turn for User A
        with sm.begin() as db:
            conv = ChatConversation(user_id=uid_a)
            db.add(conv)
            db.flush()
            db.add(ChatMessageRecord(conversation_id=conv.id, role="user", text="Hello Genie", tools_json=[]))

        # User A sees own conversation; User B sees empty
        res_a = client_a.get("/api/chat/conversations/latest")
        assert res_a.status_code == 200
        assert len(res_a.json()["messages"]) == 1
        assert res_a.json()["messages"][0]["text"] == "Hello Genie"

        res_b = client_b.get("/api/chat/conversations/latest")
        assert res_b.status_code == 200
        assert res_b.json()["messages"] == []

        # Reset requires CSRF and clears active conversation
        assert client_a.post("/api/chat/conversations/reset").status_code == 403
        reset_res = client_a.post("/api/chat/conversations/reset", headers=csrf_a)
        assert reset_res.status_code == 200
        assert client_a.get("/api/chat/conversations/latest").json()["messages"] == []

        # MCP token regeneration revokes old token and issues working new token
        regen = client_a.post("/api/session/mcp-token", headers=csrf_a)
        assert regen.status_code == 200
        new_tok = regen.json()["mcp_token"]
        assert new_tok != tok_a
        assert client_a.get("/api/cart", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 401
        assert client_a.get("/api/cart", headers={"Authorization": f"Bearer {new_tok}"}).status_code == 200
