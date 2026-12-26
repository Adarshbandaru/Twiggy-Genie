"""Phase 4 comprehensive commerce transaction, security, concurrency, and lifecycle tests."""

from __future__ import annotations

from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.auth import hash_token, utc_now
from app.caveats import POSSIBLE_UNLISTED_GLUTEN_IDS, STRICT_JAIN_REVIEW_PEANUT_IDS
from app.commerce import CommerceError, CommerceService
from app.config import settings
from app.db import get_db
from app.main import create_app
from app.models import DeliveryAddress, Dish, Order, OrderConfirmation, Restaurant, UserProfile
from app.seed import seed_database


def _assert_safe_test_db(app_db_name: str | None, test_db_name: str) -> None:
    if not test_db_name.endswith("_test"):
        raise RuntimeError(f"Refusing non-test DB: {test_db_name!r}")
    if app_db_name and test_db_name == app_db_name:
        raise RuntimeError(f"Refusing app DB: {test_db_name!r}")


@pytest.fixture(scope="module")
def commerce_env() -> Generator[dict[str, object], None, None]:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_comm_{uuid4().hex[:12]}_test"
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
        yield {"sm": test_sm, "client": TestClient(test_app)}
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


def _create_user_with_address(
    client: TestClient,
    sm: sessionmaker[Session],
    *,
    diet: str = "nonveg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int = 5000,
) -> tuple[str, UUID, UUID]:
    resp = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert resp.status_code == 200
    token = resp.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    profile = client.get("/api/profile", headers=headers).json()
    addr = client.post(
        "/api/addresses",
        headers=headers,
        json={
            "label": "Home",
            "address_line": "100 MG Road",
            "city": city,
            "lat": 12.9716,
            "lng": 77.5946,
            "is_default": True,
        },
    )
    assert addr.status_code == 201
    return token, UUID(profile["user_id"]), UUID(addr.json()["id"])


def _find_dish(
    sm: sessionmaker[Session],
    *,
    open_rest: bool = True,
    veg_type: str | None = None,
    jain_friendly: bool | None = None,
    require_allergen: str | None = None,
    empty_allergens: bool = False,
    dish_ids: frozenset[str] | None = None,
    min_price: int = 1,
) -> Dish:
    with sm() as db:
        stmt = select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id)
        stmt = stmt.where(Restaurant.is_open.is_(open_rest), Dish.price >= min_price)
        if veg_type is not None:
            stmt = stmt.where(Dish.veg_type == veg_type)
        if jain_friendly is not None:
            stmt = stmt.where(Dish.jain_friendly.is_(jain_friendly))
        if dish_ids is not None:
            stmt = stmt.where(Dish.id.in_(dish_ids))
        for d in db.scalars(stmt.order_by(Dish.id.asc())):
            if empty_allergens and len(d.allergens) == 0:
                return d
            if require_allergen and require_allergen in d.allergens:
                return d
            if not empty_allergens and not require_allergen:
                return d
    raise AssertionError("No matching dish found in test catalog")


def _get_profile(db: Session, user_id: UUID) -> UserProfile:
    p = db.scalar(select(UserProfile).where(UserProfile.user_id == user_id))
    assert p is not None
    return p


def test_cart_guards_policy_caveats_and_server_pricing(commerce_env: dict[str, object]) -> None:
    sm: sessionmaker[Session] = commerce_env["sm"]  # type: ignore[assignment]
    client: TestClient = commerce_env["client"]  # type: ignore[assignment]

    _, uid_veg, _ = _create_user_with_address(client, sm, diet="veg", allergens=["gluten"])
    _, uid_jain, _ = _create_user_with_address(client, sm, diet="jain", allergens=[])
    _, uid_other, _ = _create_user_with_address(client, sm, diet="nonveg", allergens=[])

    closed_dish = _find_dish(sm, open_rest=False)
    nonveg_dish = _find_dish(sm, open_rest=True, veg_type="nonveg")
    empty_alg_dish = _find_dish(sm, open_rest=True, veg_type="veg", empty_allergens=True)
    bhel_dish = _find_dish(sm, open_rest=True, dish_ids=POSSIBLE_UNLISTED_GLUTEN_IDS)
    peanut_jain = _find_dish(sm, open_rest=True, dish_ids=STRICT_JAIN_REVIEW_PEANUT_IDS)
    safe_veg_with_dairy = _find_dish(sm, open_rest=True, veg_type="veg", require_allergen="dairy")
    # Ensure safe_veg_with_dairy is gluten-free
    with sm() as db:
        safe_veg = next(
            d
            for d in db.scalars(
                select(Dish)
                .join(Restaurant, Dish.restaurant_id == Restaurant.id)
                .where(Restaurant.is_open.is_(True), Dish.veg_type == "veg")
                .order_by(Dish.id.asc())
            )
            if d.allergens and "gluten" not in d.allergens
        )
        other_rest_dish = next(
            d
            for d in db.scalars(
                select(Dish)
                .join(Restaurant, Dish.restaurant_id == Restaurant.id)
                .where(Restaurant.is_open.is_(True), Dish.restaurant_id != safe_veg.restaurant_id)
                .order_by(Dish.id.asc())
            )
            if d.allergens and "gluten" not in d.allergens
        )
    assert safe_veg_with_dairy is not None

    with sm() as db:
        svc = CommerceService(db)
        p_veg = _get_profile(db, uid_veg)
        p_jain = _get_profile(db, uid_jain)

        # Invalid dish ID & quantity
        with pytest.raises(CommerceError) as exc:
            svc.add_to_cart(uid_veg, p_veg, "D9999", 1)
        assert exc.value.code == "NOT_FOUND"

        with pytest.raises(CommerceError) as exc:
            svc.add_to_cart(uid_veg, p_veg, safe_veg.id, 0)
        assert exc.value.code == "VALIDATION_ERROR"

        with pytest.raises(CommerceError) as exc:
            svc.add_to_cart(uid_veg, p_veg, safe_veg.id, 26)
        assert exc.value.code == "VALIDATION_ERROR"

        # Closed restaurant
        with pytest.raises(CommerceError) as exc:
            svc.add_to_cart(uid_veg, p_veg, closed_dish.id, 1)
        assert exc.value.code == "RESTAURANT_CLOSED"

        # Diet violations (veg->nonveg, jain->Peanut Chikki caveat)
        with pytest.raises(CommerceError) as exc:
            svc.add_to_cart(uid_veg, p_veg, nonveg_dish.id, 1)
        assert exc.value.code == "DIET_VIOLATION"

        with pytest.raises(CommerceError) as exc:
            svc.add_to_cart(uid_jain, p_jain, peanut_jain.id, 1)
        assert exc.value.code == "DIET_VIOLATION"

        # Fail-closed empty allergen metadata & Bhel Puri gluten caveat
        with pytest.raises(CommerceError) as exc:
            svc.add_to_cart(uid_veg, p_veg, empty_alg_dish.id, 1)
        assert exc.value.code == "ALLERGEN_CONFLICT"

        with pytest.raises(CommerceError) as exc:
            svc.add_to_cart(uid_veg, p_veg, bhel_dish.id, 1)
        assert exc.value.code == "ALLERGEN_CONFLICT"

        # Valid add + server-side Decimal pricing + single-restaurant guard
        cart_view = svc.add_to_cart(uid_veg, p_veg, safe_veg.id, 2)
        expected_sub = Decimal(safe_veg.price) * 2
        expected_tax = (expected_sub * Decimal("0.05")).quantize(Decimal("0.01"))
        expected_total = expected_sub + Decimal("40.00") + Decimal("5.00") + expected_tax
        assert cart_view["subtotal"] == f"{expected_sub:.2f}"
        assert cart_view["tax_amount"] == f"{expected_tax:.2f}"
        assert cart_view["total_amount"] == f"{expected_total:.2f}"
        assert cart_view["allergens_verified"] is False

        with pytest.raises(CommerceError) as exc:
            svc.add_to_cart(uid_veg, p_veg, other_rest_dish.id, 1)
        assert exc.value.code == "RESTAURANT_MISMATCH"
        db.commit()

    # Cross-user cart isolation: uid_other sees an empty cart
    with sm() as db:
        other_view = CommerceService(db).view_cart(uid_other, _get_profile(db, uid_other))
        assert other_view["items"] == []
        assert other_view["total_amount"] == "0.00"


def test_order_history_is_scoped_paginated_and_immutable(commerce_env: dict[str, object]) -> None:
    sm: sessionmaker[Session] = commerce_env["sm"]  # type: ignore[assignment]
    client: TestClient = commerce_env["client"]  # type: ignore[assignment]

    def register(email: str) -> tuple[str, UUID, TestClient]:
        tc = TestClient(client.app)
        reg = tc.post(
            "/api/auth/register",
            headers={"Origin": "http://localhost:5180"},
            json={
                "email": email,
                "password": "StrongPassword!123",
                "diet": "nonveg",
                "allergens": [],
                "city": "Bengaluru",
                "budget": 5000,
            },
        )
        assert reg.status_code == 201
        uid = UUID(reg.json()["user_id"])
        token = reg.json()["mcp_token"]
        address = tc.post(
            "/api/addresses",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "label": "Home",
                "address_line": "100 MG Road",
                "city": "Bengaluru",
                "lat": 12.9716,
                "lng": 77.5946,
                "is_default": True,
            },
        )
        assert address.status_code == 201
        return token, uid, tc

    _, uid_a, client_a = register("history-a@example.com")
    _, uid_b, client_b = register("history-b@example.com")
    dish = _find_dish(sm, open_rest=True, veg_type="veg", min_price=100)

    def place(uid: UUID, key: str) -> str:
        with sm.begin() as db:
            svc = CommerceService(db)
            profile = _get_profile(db, uid)
            svc.add_to_cart(uid, profile, dish.id, 2)
            preview = svc.preview_order(uid, profile)
            placed = svc.place_order(uid, profile, preview["confirmation_token"], key)
            return placed["order_id"]

    order_a1 = place(uid_a, "history-a-1")
    order_a2 = place(uid_a, "history-a-2")
    order_b = place(uid_b, "history-b-1")

    page_a = client_a.get("/api/orders?limit=1&offset=0")
    assert page_a.status_code == 200
    body_a = page_a.json()
    assert body_a["pagination"]["limit"] == 1
    assert body_a["pagination"]["total"] == 2
    assert len(body_a["orders"]) == 1
    assert all(order["restaurant_name"] for order in body_a["orders"])
    assert all(order["address"] for order in body_a["orders"])
    assert all(order["items"] for order in body_a["orders"])
    assert all("confirmation_token" not in order for order in body_a["orders"])

    page_b = client_b.get("/api/orders?limit=100&offset=0")
    assert page_b.status_code == 200
    ids_b = {order["order_id"] for order in page_b.json()["orders"]}
    assert ids_b == {order_b}
    assert order_a1 not in ids_b
    assert order_a2 not in ids_b

    detail = client_b.get(f"/api/orders/{order_b}")
    assert detail.status_code == 200
    assert detail.json()["order_id"] == order_b
    denied = client_a.get(f"/api/orders/{order_b}")
    assert denied.status_code == 404

    unauthenticated = client.get("/api/orders")
    assert unauthenticated.status_code == 403


def test_order_history_delivered_cancelled_isolation_pagination_and_snapshots(
    commerce_env: dict[str, object],
) -> None:
    sm: sessionmaker[Session] = commerce_env["sm"]  # type: ignore[assignment]
    client: TestClient = commerce_env["client"]  # type: ignore[assignment]

    def register(email: str) -> tuple[UUID, TestClient]:
        tc = TestClient(client.app)
        reg = tc.post(
            "/api/auth/register",
            headers={"Origin": "http://localhost:5180"},
            json={
                "email": email,
                "password": "StrongPassword!123",
                "diet": "veg",
                "allergens": [],
                "city": "Bengaluru",
                "budget": 5000,
            },
        )
        assert reg.status_code == 201
        uid = UUID(reg.json()["user_id"])
        token = reg.json()["mcp_token"]
        address = tc.post(
            "/api/addresses",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "label": "Snapshot Home",
                "address_line": "Original historical address",
                "city": "Bengaluru",
                "lat": 12.9716,
                "lng": 77.5946,
                "is_default": True,
            },
        )
        assert address.status_code == 201
        return uid, tc

    uid_a, client_a = register("history-status-a@example.com")
    uid_b, client_b = register("history-status-b@example.com")
    dish = _find_dish(sm, open_rest=True, veg_type="veg", empty_allergens=True)

    def place(uid: UUID, key: str, quantity: int) -> str:
        with sm.begin() as db:
            svc = CommerceService(db)
            profile = _get_profile(db, uid)
            svc.add_to_cart(uid, profile, dish.id, quantity)
            preview = svc.preview_order(uid, profile)
            return svc.place_order(uid, profile, preview["confirmation_token"], key)["order_id"]

    active_id = place(uid_a, "history-status-active", 1)
    cancelled_id = place(uid_a, "history-status-cancelled", 2)
    with sm.begin() as db:
        CommerceService(db).cancel_order(uid_a, UUID(cancelled_id), "Verification cancellation")

    delivered_id = place(uid_a, "history-status-delivered", 3)
    with sm.begin() as db:
        svc = CommerceService(db)
        for _ in range(4):
            svc.advance_order_status(uid_a, UUID(delivered_id), "Verification lifecycle")

    user_b_id = place(uid_b, "history-status-user-b", 1)

    page = client_a.get("/api/orders?limit=1&offset=0")
    assert page.status_code == 200
    assert page.json()["pagination"]["total"] == 3
    assert page.json()["pagination"]["count"] == 1
    assert page.json()["pagination"]["has_more"] is True

    all_a = client_a.get("/api/orders?limit=100&offset=0")
    assert all_a.status_code == 200
    ids_a = {order["order_id"] for order in all_a.json()["orders"]}
    statuses_a = {order["order_id"]: order["status"] for order in all_a.json()["orders"]}
    assert ids_a == {active_id, cancelled_id, delivered_id}
    assert statuses_a[active_id] == "PLACED"
    assert statuses_a[cancelled_id] == "CANCELLED"
    assert statuses_a[delivered_id] == "DELIVERED"
    assert user_b_id not in ids_a

    all_b = client_b.get("/api/orders?limit=100&offset=0")
    assert all_b.status_code == 200
    assert {order["order_id"] for order in all_b.json()["orders"]} == {user_b_id}

    assert client_a.get(f"/api/orders/{user_b_id}").status_code == 404
    assert client_b.get(f"/api/orders/{active_id}").status_code == 404

    delivered = client_a.get(f"/api/orders/{delivered_id}")
    assert delivered.status_code == 200
    delivered_body = delivered.json()
    assert delivered_body["status"] == "DELIVERED"
    assert delivered_body["items"][0]["quantity"] == 3
    assert Decimal(delivered_body["items"][0]["line_total"]) == Decimal(delivered_body["items"][0]["unit_price"]) * 3
    assert delivered_body["address"]["address_line"] == "Original historical address"
    assert delivered_body["address"]["label"] == "Snapshot Home"

    cancelled = client_a.get(f"/api/orders/{cancelled_id}")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["items"][0]["quantity"] == 2

    snapshot_address = delivered_body["address"].copy()
    snapshot_items = [dict(item) for item in delivered_body["items"]]
    snapshot_total = delivered_body["total_amount"]

    with sm.begin() as db:
        profile = _get_profile(db, uid_a)
        profile.city = "Mumbai"
        address = db.scalar(
            select(DeliveryAddress).where(
                DeliveryAddress.user_id == uid_a,
                DeliveryAddress.is_default.is_(True),
            )
        )
        assert address is not None
        address.label = "Changed Current Address"
        address.address_line = "Changed current address"
        address.city = "Mumbai"
        address.lat = 19.0760
        address.lng = 72.8777

    after = client_a.get(f"/api/orders/{delivered_id}")
    assert after.status_code == 200
    after_body = after.json()
    assert after_body["address"] == snapshot_address
    assert after_body["items"] == snapshot_items
    assert after_body["total_amount"] == snapshot_total


def test_confirmation_guards_replay_mutation_expiry_and_idempotency(
    commerce_env: dict[str, object],
) -> None:
    sm: sessionmaker[Session] = commerce_env["sm"]  # type: ignore[assignment]
    client: TestClient = commerce_env["client"]  # type: ignore[assignment]

    _, uid_a, _ = _create_user_with_address(client, sm, diet="nonveg", allergens=[])
    _, uid_b, _ = _create_user_with_address(client, sm, diet="nonveg", allergens=[])
    dish = _find_dish(sm, open_rest=True, veg_type="veg", min_price=100)

    with sm.begin() as db:
        svc = CommerceService(db)
        p_a = _get_profile(db, uid_a)
        svc.add_to_cart(uid_a, p_a, dish.id, 1)
        preview = svc.preview_order(uid_a, p_a)
        conf_tok = preview["confirmation_token"]

    # Wrong-user confirmation rejected
    with sm() as db:
        with pytest.raises(CommerceError) as exc:
            CommerceService(db).place_order(uid_b, _get_profile(db, uid_b), conf_tok, "idem-b-1")
        assert exc.value.code == "CONFIRMATION_REQUIRED"

    # Mutate cart after preview -> CART_MODIFIED
    with sm.begin() as db:
        svc = CommerceService(db)
        svc.add_to_cart(uid_a, _get_profile(db, uid_a), dish.id, 1)
    with sm() as db:
        with pytest.raises(CommerceError) as exc:
            CommerceService(db).place_order(uid_a, _get_profile(db, uid_a), conf_tok, "idem-a-mut")
        assert exc.value.code == "CART_MODIFIED"

    # Expired confirmation rejected
    with sm.begin() as db:
        fresh_preview = CommerceService(db).preview_order(uid_a, _get_profile(db, uid_a))
        exp_tok = fresh_preview["confirmation_token"]
        row = db.scalar(select(OrderConfirmation).where(OrderConfirmation.token_hash == hash_token(exp_tok)))
        assert row is not None
        row.created_at = utc_now() - timedelta(minutes=10)
        row.expires_at = utc_now() - timedelta(minutes=5)
    with sm() as db:
        with pytest.raises(CommerceError) as exc:
            CommerceService(db).place_order(uid_a, _get_profile(db, uid_a), exp_tok, "idem-a-exp")
        assert exc.value.code == "CONFIRMATION_EXPIRED"

    # Valid placement + matching idempotent retry + mismatched idempotency key CONFLICT + replay rejection
    with sm.begin() as db:
        valid_preview = CommerceService(db).preview_order(uid_a, _get_profile(db, uid_a))
        valid_tok = valid_preview["confirmation_token"]
    with sm.begin() as db:
        order1 = CommerceService(db).place_order(uid_a, _get_profile(db, uid_a), valid_tok, "idem-a-ok")
    with sm.begin() as db:
        order_retry = CommerceService(db).place_order(uid_a, _get_profile(db, uid_a), valid_tok, "idem-a-ok")
    assert order1["order_id"] == order_retry["order_id"]

    # Reusing same idempotency_key with a different confirmation_token must return CONFLICT
    with sm() as db:
        with pytest.raises(CommerceError) as exc:
            CommerceService(db).place_order(uid_a, _get_profile(db, uid_a), exp_tok, "idem-a-ok")
        assert exc.value.code == "CONFLICT"

    with sm() as db:
        with pytest.raises(CommerceError) as exc:
            CommerceService(db).place_order(uid_a, _get_profile(db, uid_a), valid_tok, "idem-a-replay")
        assert exc.value.code == "CONFIRMATION_ALREADY_USED"


def test_concurrent_placement_allows_exactly_one_order(commerce_env: dict[str, object]) -> None:
    sm: sessionmaker[Session] = commerce_env["sm"]  # type: ignore[assignment]
    client: TestClient = commerce_env["client"]  # type: ignore[assignment]

    _, uid, _ = _create_user_with_address(client, sm, diet="nonveg", allergens=[])
    dish = _find_dish(sm, open_rest=True, veg_type="veg")

    with sm.begin() as db:
        svc = CommerceService(db)
        p = _get_profile(db, uid)
        svc.add_to_cart(uid, p, dish.id, 1)
        conf_tok = svc.preview_order(uid, p)["confirmation_token"]

    barrier = Barrier(2)

    def _attempt(idem_key: str) -> str:
        barrier.wait()
        with sm() as db:
            try:
                res = CommerceService(db).place_order(uid, _get_profile(db, uid), conf_tok, idem_key)
                db.commit()
                return f"OK:{res['order_id']}"
            except CommerceError as exc:
                db.rollback()
                return f"ERR:{exc.code}"

    with ThreadPoolExecutor(max_workers=2) as pool:
        r1 = pool.submit(_attempt, "concurrent-1")
        r2 = pool.submit(_attempt, "concurrent-2")
        outcomes = sorted([r1.result(), r2.result()])

    assert outcomes[0].startswith("ERR:")
    assert outcomes[1].startswith("OK:")

    with sm() as db:
        count = db.scalar(select(func.count()).select_from(Order).where(Order.user_id == uid))
        assert count == 1


def _create_interactive_hv_user(
    client: TestClient,
    *,
    diet: str = "nonveg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int = 20000,
):
    import base64, hashlib, json, struct
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    origin = "http://localhost:5180"
    reg = client.post(
        "/api/auth/register",
        headers={"Origin": origin},
        json={
            "email": f"hv-{uuid4().hex[:8]}@example.com",
            "password": "CorrectHorseBatteryStaple!99",
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
            "budget": budget,
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    uid = UUID(data["user_id"])
    mcp_tok = data["mcp_token"]
    csrf = data["csrf_token"]
    cookies = {"tg_session": reg.cookies["tg_session"]}
    headers = {"Origin": origin, "X-CSRF-Token": csrf}

    client.post(
        "/api/addresses",
        headers={"Authorization": f"Bearer {mcp_tok}"},
        json={"label": "Home", "address_line": "100 MG Rd", "city": city, "lat": 12.9716, "lng": 77.5946, "is_default": True},
    )

    priv = ec.generate_private_key(ec.SECP256R1())
    pub_pem = priv.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode("utf-8")
    cred_id = f"cred-{uuid4().hex[:10]}"
    ro = client.post("/api/webauthn/register/options", cookies=cookies, headers=headers)
    assert ro.status_code == 200
    rv = client.post(
        "/api/webauthn/register/verify",
        cookies=cookies,
        headers=headers,
        json={"challenge": ro.json()["challenge"], "credential_id": cred_id, "public_key_pem": pub_pem},
    )
    assert rv.status_code == 201

    def sign_assertion(challenge: str, sign_count: int) -> dict[str, str]:
        cd = json.dumps({"type": "webauthn.get", "challenge": challenge, "origin": origin}, separators=(",", ":")).encode("utf-8")
        ad = hashlib.sha256(b"localhost").digest() + bytes([0x05]) + struct.pack(">I", sign_count)
        sig = priv.sign(ad + hashlib.sha256(cd).digest(), ec.ECDSA(hashes.SHA256()))
        b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")
        return {"credential_id": cred_id, "client_data_json": b64(cd), "authenticator_data": b64(ad), "signature": b64(sig)}

    return uid, mcp_tok, cookies, headers, sign_assertion


def test_high_value_order_requires_separate_rest_approval(commerce_env: dict[str, object]) -> None:
    sm: sessionmaker[Session] = commerce_env["sm"]  # type: ignore[assignment]
    client: TestClient = commerce_env["client"]  # type: ignore[assignment]

    uid, mcp_tok, cookies, csrf_headers, sign_assertion = _create_interactive_hv_user(client, budget=10000)
    dish = _find_dish(sm, open_rest=True, min_price=300)

    with sm.begin() as db:
        svc = CommerceService(db)
        p = _get_profile(db, uid)
        svc.add_to_cart(uid, p, dish.id, 8)
        preview = svc.preview_order(uid, p)
        assert preview["requires_high_value_approval"] is True
        conf_tok = preview["confirmation_token"]

    # Missing high_value_approval_token rejected
    with sm() as db:
        with pytest.raises(CommerceError) as exc:
            CommerceService(db).place_order(uid, _get_profile(db, uid), conf_tok, "hv-1")
        assert exc.value.code == "HIGH_VALUE_CONFIRMATION_REQUIRED"

    # Bearer token alone (fresh client with NO browser cookie) MUST be rejected (403)
    conf_id = preview["confirmation_id"]
    bare_client = TestClient(client.app)
    assert bare_client.get(f"/api/orders/confirmations/{conf_id}/review", headers={"Authorization": f"Bearer {mcp_tok}"}).status_code == 403

    rev_resp = client.get(f"/api/orders/confirmations/{conf_id}/review", cookies=cookies)
    assert rev_resp.status_code == 200
    review = rev_resp.json()
    assert "human_approval_nonce" not in review

    # CSRF required on nonce POST
    assert client.post(f"/api/orders/confirmations/{conf_id}/review-nonce", cookies=cookies, headers={"Origin": "http://localhost:5180"}).status_code == 403
    nonce = client.post(f"/api/orders/confirmations/{conf_id}/review-nonce", cookies=cookies, headers=csrf_headers).json()["human_approval_nonce"]
    ch = client.post("/api/webauthn/approval/options", cookies=cookies, headers=csrf_headers, json={"confirmation_id": conf_id}).json()["challenge"]

    # Wrong nonce rejected (403)
    assert client.post(
        "/api/orders/high-value-approval",
        cookies=cookies,
        headers=csrf_headers,
        json={
            "confirmation_token": conf_tok,
            "human_approval_nonce": "wrong-nonce-value-1234567890",
            "acknowledged_total": review["total_amount"],
            "acknowledged_cart_hash": review["cart_hash"],
            "webauthn_assertion": sign_assertion(ch, 1),
        },
    ).status_code == 403

    # Valid approval with verified ES256 WebAuthn assertion succeeds
    hv_resp = client.post(
        "/api/orders/high-value-approval",
        cookies=cookies,
        headers=csrf_headers,
        json={
            "confirmation_token": conf_tok,
            "human_approval_nonce": nonce,
            "acknowledged_total": review["total_amount"],
            "acknowledged_cart_hash": review["cart_hash"],
            "webauthn_assertion": sign_assertion(ch, 1),
        },
    )
    assert hv_resp.status_code == 200
    hv_tok = hv_resp.json()["high_value_approval_token"]

    # Duplicate approval rejected
    assert client.post(
        "/api/orders/high-value-approval",
        cookies=cookies,
        headers=csrf_headers,
        json={
            "confirmation_token": conf_tok,
            "human_approval_nonce": nonce,
            "acknowledged_total": review["total_amount"],
            "acknowledged_cart_hash": review["cart_hash"],
            "webauthn_assertion": sign_assertion(ch, 2),
        },
    ).status_code in (403, 409)

    with sm.begin() as db:
        order = CommerceService(db).place_order(uid, _get_profile(db, uid), conf_tok, "hv-1", hv_tok)
        assert order["status"] == "PLACED"


def test_order_lifecycle_cancellation_boundary_and_cross_user_isolation(
    commerce_env: dict[str, object],
) -> None:
    sm: sessionmaker[Session] = commerce_env["sm"]  # type: ignore[assignment]
    client: TestClient = commerce_env["client"]  # type: ignore[assignment]

    _, uid_a, _ = _create_user_with_address(client, sm, diet="nonveg", allergens=[])
    _, uid_b, _ = _create_user_with_address(client, sm, diet="nonveg", allergens=[])
    dish = _find_dish(sm, open_rest=True, veg_type="veg")

    def _place(uid: UUID, key: str) -> UUID:
        with sm.begin() as db:
            svc = CommerceService(db)
            p = _get_profile(db, uid)
            svc.add_to_cart(uid, p, dish.id, 1)
            tok = svc.preview_order(uid, p)["confirmation_token"]
            return UUID(svc.place_order(uid, p, tok, key)["order_id"])

    # 1. Cancel in PLACED succeeds
    oid_placed = _place(uid_a, "lc-placed")
    with sm.begin() as db:
        res = CommerceService(db).cancel_order(uid_a, oid_placed, "Changed mind")
        assert res["status"] == "CANCELLED"
        assert [t["to_status"] for t in res["transitions"]] == ["PLACED", "CANCELLED"]

    # 2. Cancel in ACCEPTED succeeds; cross-user track/cancel blocked
    oid_accepted = _place(uid_a, "lc-accepted")
    with sm.begin() as db:
        assert CommerceService(db).advance_order_status(uid_a, oid_accepted)["status"] == "ACCEPTED"
    with sm() as db:
        with pytest.raises(CommerceError) as exc:
            CommerceService(db).track_order(uid_b, oid_accepted)
        assert exc.value.code == "NOT_FOUND"
        with pytest.raises(CommerceError) as exc:
            CommerceService(db).cancel_order(uid_b, oid_accepted)
        assert exc.value.code == "NOT_FOUND"
    with sm.begin() as db:
        assert CommerceService(db).cancel_order(uid_a, oid_accepted)["status"] == "CANCELLED"

    # 3. Full forward lifecycle; cancel rejected from PREPARING onwards
    oid_full = _place(uid_a, "lc-full")
    with sm.begin() as db:
        svc = CommerceService(db)
        assert svc.advance_order_status(uid_a, oid_full)["status"] == "ACCEPTED"
        assert svc.advance_order_status(uid_a, oid_full)["status"] == "PREPARING"
    with sm() as db:
        with pytest.raises(CommerceError) as exc:
            CommerceService(db).cancel_order(uid_a, oid_full)
        assert exc.value.code == "INVALID_STATE"
    with sm.begin() as db:
        svc = CommerceService(db)
        assert svc.advance_order_status(uid_a, oid_full)["status"] == "OUT_FOR_DELIVERY"
        final = svc.advance_order_status(uid_a, oid_full)
        assert final["status"] == "DELIVERED"
        assert [t["to_status"] for t in final["transitions"]] == [
            "PLACED",
            "ACCEPTED",
            "PREPARING",
            "OUT_FOR_DELIVERY",
            "DELIVERED",
        ]
    with sm() as db:
        with pytest.raises(CommerceError) as exc:
            CommerceService(db).advance_order_status(uid_a, oid_full)
        assert exc.value.code == "INVALID_STATE"


def test_high_value_snapshot_integrity_revalidation_and_concurrency(
    commerce_env: dict[str, object],
) -> None:
    sm: sessionmaker[Session] = commerce_env["sm"]  # type: ignore[assignment]
    client: TestClient = commerce_env["client"]  # type: ignore[assignment]

    uid, _, cookies, csrf_headers, sign_assertion = _create_interactive_hv_user(client, budget=20000)
    dish = _find_dish(sm, open_rest=True, veg_type="veg", min_price=300)
    orig_price = dish.price

    with sm.begin() as db:
        svc = CommerceService(db)
        p = _get_profile(db, uid)
        svc.add_to_cart(uid, p, dish.id, 8)
        prev = svc.preview_order(uid, p)
        conf_id = prev["confirmation_id"]
        conf_tok = prev["confirmation_token"]

    # Mutate Cart A -> Cart B: review GET & nonce POST reject (409)
    with sm.begin() as db:
        CommerceService(db).add_to_cart(uid, _get_profile(db, uid), dish.id, 1)
    assert client.get(f"/api/orders/confirmations/{conf_id}/review", cookies=cookies).status_code == 409
    assert client.post(f"/api/orders/confirmations/{conf_id}/review-nonce", cookies=cookies, headers=csrf_headers).status_code == 409

    # Restore Cart A (qty=8)
    from app.models import Cart, CartItem
    with sm.begin() as db:
        cart = db.scalar(select(Cart).where(Cart.user_id == uid))
        assert cart is not None
        item = db.scalar(select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id))
        assert item is not None
        item.quantity = 8

    rev_data = client.get(f"/api/orders/confirmations/{conf_id}/review", cookies=cookies).json()
    assert rev_data["items"][0]["quantity"] == 8
    nonce = client.post(f"/api/orders/confirmations/{conf_id}/review-nonce", cookies=cookies, headers=csrf_headers).json()["human_approval_nonce"]
    ch = client.post("/api/webauthn/approval/options", cookies=cookies, headers=csrf_headers, json={"confirmation_id": conf_id}).json()["challenge"]

    payload = {
        "confirmation_token": conf_tok,
        "human_approval_nonce": nonce,
        "acknowledged_total": rev_data["total_amount"],
        "acknowledged_cart_hash": rev_data["cart_hash"],
        "webauthn_assertion": sign_assertion(ch, 1),
    }

    # Price change -> 409
    with sm.begin() as db:
        d_row = db.get(Dish, dish.id); assert d_row is not None; d_row.price = orig_price + 10
    try:
        assert client.post("/api/orders/high-value-approval", cookies=cookies, headers=csrf_headers, json=payload).status_code == 409
    finally:
        with sm.begin() as db:
            d_row = db.get(Dish, dish.id); assert d_row is not None; d_row.price = orig_price

    # Restaurant closed -> 409
    with sm.begin() as db:
        r_row = db.get(Restaurant, dish.restaurant_id); assert r_row is not None; r_row.is_open = False
    try:
        assert client.post("/api/orders/high-value-approval", cookies=cookies, headers=csrf_headers, json=payload).status_code == 409
    finally:
        with sm.begin() as db:
            r_row = db.get(Restaurant, dish.restaurant_id); assert r_row is not None; r_row.is_open = True

    # Profile allergen change -> 409
    with sm.begin() as db:
        p_row = _get_profile(db, uid); p_row.allergens = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"]
    try:
        assert client.post("/api/orders/high-value-approval", cookies=cookies, headers=csrf_headers, json=payload).status_code == 409
    finally:
        with sm.begin() as db:
            p_row = _get_profile(db, uid); p_row.allergens = []

    # Concurrent approval attempts racing same nonce & challenge -> exact 1 succeeds (200)
    barrier = Barrier(2)
    def _approve() -> int:
        tc = TestClient(client.app)
        tc.cookies.set("tg_session", cookies["tg_session"])
        barrier.wait()
        return tc.post("/api/orders/high-value-approval", headers=csrf_headers, json=payload).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_approve)
        f2 = pool.submit(_approve)
        codes = sorted([f1.result(), f2.result()])
    assert codes[0] == 200 and codes[1] in (403, 409)
