"""Regression tests for DEF-P2-001: genuine multi-city address collection, validation, and ETA."""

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

from app.auth import authenticate_bearer_token
from app.commerce import CommerceError, CommerceService
from app.config import settings
from app.db import get_db
from app.main import create_app
from app.models import Dish, Restaurant
from app.seed import seed_database


def _assert_safe_test_db(app_db_name: str | None, test_db_name: str) -> None:
    if not test_db_name.endswith("_test"):
        raise RuntimeError(f"Refusing non-test DB: {test_db_name!r}")
    if app_db_name and test_db_name == app_db_name:
        raise RuntimeError(f"Refusing app DB: {test_db_name!r}")


@pytest.fixture(scope="module")
def addr_env() -> Generator[dict[str, object], None, None]:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_addr_{uuid4().hex[:12]}_test"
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


def _register_interactive(client: TestClient, *, city: str) -> tuple[str, str]:
    email = f"defp2_{city.lower()}_{uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/auth/register",
        headers={"Origin": "http://localhost:5180"},
        json={
            "email": email,
            "password": "StrongPassword!2026",
            "diet": "nonveg",
            "allergens": [],
            "city": city,
            "budget": 2000,
        },
    )
    assert res.status_code == 201
    return res.json()["mcp_token"], email


def test_multi_city_registration_address_persistence_and_validation(addr_env: dict[str, object]) -> None:
    client: TestClient = addr_env["client"]  # type: ignore[assignment]

    city_cases = [
        ("Mumbai", "Flat 12, Marine Drive, Mumbai", 18.9432, 72.8235),
        ("Delhi", "B-14 Connaught Place, New Delhi", 28.6315, 77.2167),
        ("Hyderabad", "Plot 8, Jubilee Hills, Hyderabad", 17.4326, 78.4071),
    ]

    for city, line, lat, lng in city_cases:
        token, _ = _register_interactive(client, city=city)
        headers = {"Authorization": f"Bearer {token}"}

        # Missing/invalid/blank address payloads must fail with 422
        assert client.post(
            "/api/addresses",
            headers=headers,
            json={"label": "Home", "address_line": "   ", "city": city, "lat": lat, "lng": lng, "is_default": True},
        ).status_code == 422
        assert client.post(
            "/api/addresses",
            headers=headers,
            json={"label": "Home", "address_line": line, "city": city, "is_default": True},
        ).status_code == 422
        assert client.post(
            "/api/addresses",
            headers=headers,
            json={"label": "Home", "address_line": line, "city": city, "lat": 95.0, "lng": lng, "is_default": True},
        ).status_code == 422

        # Cross-city / Null Island coordinates MUST be rejected with 422
        assert client.post(
            "/api/addresses",
            headers=headers,
            json={"label": "Home", "address_line": line, "city": city, "lat": 0.0, "lng": 0.0, "is_default": True},
        ).status_code == 422
        wrong_city_lat, wrong_city_lng = (28.6139, 77.2090) if city != "Delhi" else (19.0760, 72.8777)
        assert client.post(
            "/api/addresses",
            headers=headers,
            json={
                "label": "Home",
                "address_line": line,
                "city": city,
                "lat": wrong_city_lat,
                "lng": wrong_city_lng,
                "is_default": True,
            },
        ).status_code == 422

        # Save genuine address
        create_res = client.post(
            "/api/addresses",
            headers=headers,
            json={"label": "Home", "address_line": line, "city": city, "lat": lat, "lng": lng, "is_default": True},
        )
        assert create_res.status_code == 201
        saved = create_res.json()
        assert saved["city"] == city
        assert saved["address_line"] == line
        assert saved["lat"] == pytest.approx(lat)
        assert saved["lng"] == pytest.approx(lng)
        assert saved["address_line"] != "100 MG Road"

        # Persisted in GET /api/addresses
        listed = client.get("/api/addresses", headers=headers).json()
        assert len(listed) == 1
        assert listed[0]["lat"] == pytest.approx(lat)
        assert listed[0]["lng"] == pytest.approx(lng)

        # PATCH changing city without updating coords to match must fail with 422
        other_city = "Chennai" if city != "Chennai" else "Pune"
        assert client.patch(
            f"/api/addresses/{saved['id']}",
            headers=headers,
            json={"city": other_city},
        ).status_code == 422


def test_incomplete_address_blocks_preview_and_eta_uses_saved_coords(addr_env: dict[str, object]) -> None:
    sm: sessionmaker = addr_env["sm"]  # type: ignore[assignment]
    client: TestClient = addr_env["client"]  # type: ignore[assignment]

    delhi_token, _ = _register_interactive(client, city="Delhi")
    other_token, _ = _register_interactive(client, city="Delhi")

    with sm() as db:
        delhi_rest = db.scalar(select(Restaurant).where(Restaurant.city == "Delhi", Restaurant.is_open.is_(True)))
        assert delhi_rest is not None
        delhi_dish = db.scalar(select(Dish).where(Dish.restaurant_id == delhi_rest.id).order_by(Dish.id.asc()))
        assert delhi_dish is not None

    # Add dish to cart BEFORE saving an address
    with sm.begin() as db:
        auth = authenticate_bearer_token(delhi_token, db)
        CommerceService(db).add_to_cart(auth.user_id, auth.profile, delhi_dish.id, 1)

    # Preview MUST fail when no valid delivery address exists
    with sm.begin() as db:
        auth = authenticate_bearer_token(delhi_token, db)
        with pytest.raises(CommerceError) as exc_info:
            CommerceService(db).preview_order(auth.user_id, auth.profile)
        assert exc_info.value.code == "NOT_FOUND"

    # Cross-user address isolation: save address for other_token, delhi_token cannot use it
    other_addr = client.post(
        "/api/addresses",
        headers={"Authorization": f"Bearer {other_token}"},
        json={
            "label": "Other",
            "address_line": "Khan Market, New Delhi",
            "city": "Delhi",
            "lat": 28.6001,
            "lng": 77.2270,
            "is_default": True,
        },
    )
    assert other_addr.status_code == 201
    other_addr_id = other_addr.json()["id"]
    assert client.get(f"/api/addresses/{other_addr_id}", headers={"Authorization": f"Bearer {delhi_token}"}).status_code == 404

    # Save genuine Delhi address near the restaurant
    save_res = client.post(
        "/api/addresses",
        headers={"Authorization": f"Bearer {delhi_token}"},
        json={
            "label": "Home",
            "address_line": "Sector 18, New Delhi",
            "city": "Delhi",
            "lat": delhi_rest.lat + 0.01,
            "lng": delhi_rest.lng + 0.01,
            "is_default": True,
        },
    )
    assert save_res.status_code == 201

    # Preview now succeeds and ETA is realistic (< 60 min, NOT ~5,000 min Bengaluru distance!)
    with sm.begin() as db:
        auth = authenticate_bearer_token(delhi_token, db)
        cart_view = CommerceService(db).view_cart(auth.user_id, auth.profile)
        preview = CommerceService(db).preview_order(auth.user_id, auth.profile)
        assert preview["address"]["city"] == "Delhi"
        assert preview["address"]["address_line"] == "Sector 18, New Delhi"
        assert preview["eta_minutes"] == cart_view["eta_minutes"]
        assert preview["eta_minutes"] < 60


def test_minimal_email_password_registration_then_progressive_profile_and_address(
    addr_env: dict[str, object],
) -> None:
    sm: sessionmaker = addr_env["sm"]  # type: ignore[assignment]
    client: TestClient = addr_env["client"]  # type: ignore[assignment]

    email = f"minimal_{uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        headers={"Origin": "http://localhost:5180"},
        json={"email": email, "password": "StrongPassword!2026"},
    )
    assert reg.status_code == 201
    token = reg.json()["mcp_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert reg.json()["profile"]["city"] == "Bengaluru"
    assert reg.json()["profile"]["budget"] is None
    assert client.get("/api/addresses", headers=headers).json() == []

    # User skips onboarding, browses, later updates preferences via PATCH /api/profile
    prof_res = client.patch(
        "/api/profile",
        headers=headers,
        json={"city": "Mumbai", "diet": "nonveg", "allergens": ["peanut"], "budget": 1800},
    )
    assert prof_res.status_code == 200
    assert prof_res.json()["city"] == "Mumbai"
    assert prof_res.json()["diet"] == "nonveg"
    assert prof_res.json()["budget"] == 1800

    # Add a Mumbai dish (safe under peanut exclusion) without an address -> preview_order MUST fail
    with sm() as db:
        mumbai_rest = db.scalar(select(Restaurant).where(Restaurant.city == "Mumbai", Restaurant.is_open.is_(True)))
        assert mumbai_rest is not None
        candidates = list(db.scalars(select(Dish).where(Dish.restaurant_id == mumbai_rest.id).order_by(Dish.id.asc())))
        mumbai_dish = next((d for d in candidates if d.allergens and "peanut" not in d.allergens), None)
        assert mumbai_dish is not None

    with sm.begin() as db:
        auth = authenticate_bearer_token(token, db)
        CommerceService(db).add_to_cart(auth.user_id, auth.profile, mumbai_dish.id, 1)
        with pytest.raises(CommerceError) as exc_info:
            CommerceService(db).preview_order(auth.user_id, auth.profile)
        assert exc_info.value.code == "NOT_FOUND"

    # Save valid Mumbai address -> preview_order succeeds
    addr_res = client.post(
        "/api/addresses",
        headers=headers,
        json={
            "label": "Home",
            "address_line": "Flat 4B, Bandra West",
            "city": "Mumbai",
            "lat": mumbai_rest.lat,
            "lng": mumbai_rest.lng,
            "is_default": True,
        },
    )
    assert addr_res.status_code == 201
    with sm.begin() as db:
        auth = authenticate_bearer_token(token, db)
        preview = CommerceService(db).preview_order(auth.user_id, auth.profile)
        assert preview["address"]["city"] == "Mumbai"
        assert preview["address"]["address_line"] == "Flat 4B, Bandra West"
