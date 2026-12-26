"""Phase 2 tests for /api/eval/token, bearer auth, profiles, addresses, and DB constraints.

Runs exclusively against an isolated disposable PostgreSQL database.
"""

from __future__ import annotations

from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from threading import Barrier, Event, Thread
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.auth import hash_token, utc_now
from app.config import settings
from app.db import get_db
from app.main import app
from app.models import AccessToken, DeliveryAddress, User, UserProfile


def _assert_safe_test_db(app_db_name: str | None, test_db_name: str) -> None:
    if not test_db_name.endswith("_test"):
        raise RuntimeError(f"Refusing non-test DB: {test_db_name!r}")
    if app_db_name and test_db_name == app_db_name:
        raise RuntimeError(f"Refusing app DB: {test_db_name!r}")


@pytest.fixture(scope="module")
def auth_test_sessionmaker() -> Generator[sessionmaker[Session], None, None]:
    app_url = make_url(settings.database_url)
    auth_test_db = f"twiggy_genie_auth_{uuid4().hex[:12]}_test"
    _assert_safe_test_db(app_url.database, auth_test_db)

    admin_url = app_url.set(database="postgres")
    test_url = app_url.set(database=auth_test_db)
    test_url_str = test_url.render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    test_engine = None
    created = False
    try:
        with admin_engine.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{auth_test_db}"'))
            created = True

        ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
        cfg = Config(str(ini_path))
        cfg.set_main_option("sqlalchemy.url", test_url_str)
        command.upgrade(cfg, "head")

        test_engine = create_engine(test_url, future=True)
        yield sessionmaker(bind=test_engine, autocommit=False, autoflush=False, future=True)
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, auth_test_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{auth_test_db}" WITH (FORCE)'))
        admin_engine.dispose()


@pytest.fixture()
def auth_db(auth_test_sessionmaker: sessionmaker[Session]) -> Generator[Session, None, None]:
    session = auth_test_sessionmaker()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(auth_test_sessionmaker: sessionmaker[Session]) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        db = auth_test_sessionmaker()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _mint_token(client: TestClient, payload: dict | None = None) -> str:
    body = payload or {"diet": "veg", "allergens": [], "city": "Hyderabad", "budget": 500}
    resp = client.post("/api/eval/token", json=body)
    assert resp.status_code == 200
    data = resp.json()
    assert set(data.keys()) == {"token"}
    assert isinstance(data["token"], str) and len(data["token"]) >= 32
    return data["token"]


def test_eval_token_exact_contract_and_fresh_users(client: TestClient, auth_db: Session) -> None:
    payload = {"diet": "veg", "allergens": [], "city": "Hyderabad", "budget": 500}
    token1 = _mint_token(client, payload)
    token2 = _mint_token(client, payload)
    assert token1 != token2

    p1 = client.get("/api/profile", headers={"Authorization": f"Bearer {token1}"}).json()
    p2 = client.get("/api/profile", headers={"Authorization": f"Bearer {token2}"}).json()
    assert p1["user_id"] != p2["user_id"]
    assert p1["diet"] == "veg" and p1["city"] == "Hyderabad" and p1["budget"] == 500

    # Confirm ONLY SHA-256 hash is stored; plaintext never persisted
    stored_tokens = list(auth_db.scalars(select(AccessToken)))
    hashes = {t.token_hash for t in stored_tokens}
    assert hash_token(token1) in hashes
    assert hash_token(token2) in hashes
    assert token1 not in hashes
    assert token2 not in hashes


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
def test_eval_token_all_allowed_diets(client: TestClient, diet: str) -> None:
    token = _mint_token(client, {"diet": diet, "allergens": ["peanut"], "city": "Bengaluru", "budget": 350})
    resp = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["diet"] == diet


def test_eval_token_normalizes_plural_allergens_and_rejects_duplicates(client: TestClient) -> None:
    token = _mint_token(client, {"diet": "veg", "allergens": ["peanuts"], "city": "Hyderabad", "budget": 500})
    resp = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["allergens"] == ["peanut"]
    assert client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut", "peanuts"], "city": "Hyderabad", "budget": 500},
    ).status_code == 422


@pytest.mark.parametrize(
    "bad_body",
    [
        {"diet": "vegan", "allergens": [], "city": "Hyderabad", "budget": 500},
        {"diet": "veg", "allergens": ["sesame"], "city": "Hyderabad", "budget": 500},
        {"diet": "veg", "allergens": [], "city": "Atlantis", "budget": 500},
        {"diet": "veg", "allergens": [], "city": "Hyderabad", "budget": "500"},
        {"diet": "veg", "allergens": [], "city": "Hyderabad", "budget": -10},
        {"diet": "veg", "allergens": [], "city": "Hyderabad", "budget": 2_147_483_648},
        {"diet": "veg", "allergens": [], "city": "Hyderabad", "extra": True},
        {"allergens": [], "city": "Hyderabad", "budget": 500},
        {"diet": "veg", "city": "Hyderabad", "budget": 500},
        {"diet": "veg", "allergens": [], "budget": 500},
        {"diet": "veg", "allergens": [], "city": "Hyderabad"},
    ],
)
def test_eval_token_rejects_invalid_payloads(client: TestClient, bad_body: dict) -> None:
    resp = client.post("/api/eval/token", json=bad_body)
    assert resp.status_code == 422


def test_auth_rejects_missing_invalid_expired_and_revoked_tokens(
    client: TestClient, auth_db: Session
) -> None:
    # Missing & invalid
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/profile", headers={"Authorization": "Bearer not-a-real-token"}).status_code == 401

    # Expired token
    expired_token = _mint_token(client)
    row = auth_db.scalar(select(AccessToken).where(AccessToken.token_hash == hash_token(expired_token)))
    assert row is not None
    row.created_at = utc_now() - timedelta(hours=2)
    row.expires_at = utc_now() - timedelta(hours=1)
    auth_db.commit()
    assert client.get("/api/profile", headers={"Authorization": f"Bearer {expired_token}"}).status_code == 401

    # Revoked token
    revoked_token = _mint_token(client)
    row2 = auth_db.scalar(select(AccessToken).where(AccessToken.token_hash == hash_token(revoked_token)))
    assert row2 is not None
    row2.revoked_at = utc_now()
    auth_db.commit()
    assert client.get("/api/profile", headers={"Authorization": f"Bearer {revoked_token}"}).status_code == 401


def test_profile_update_and_address_crud_with_default_switch(client: TestClient) -> None:
    token = _mint_token(client, {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 400})
    headers = {"Authorization": f"Bearer {token}"}

    # Update profile
    upd = client.patch("/api/profile", headers=headers, json={"diet": "jain", "allergens": ["dairy"], "budget": 600})
    assert upd.status_code == 200
    assert upd.json()["diet"] == "jain"
    assert upd.json()["allergens"] == ["dairy"]
    assert upd.json()["budget"] == 600

    # Create two addresses; second sets default -> first automatically unset
    a1 = client.post(
        "/api/addresses",
        headers=headers,
        json={"label": "Home", "address_line": "1 MG Road", "city": "Bengaluru", "lat": 12.97, "lng": 77.60, "is_default": True},
    )
    assert a1.status_code == 201 and a1.json()["is_default"] is True
    a1_id = a1.json()["id"]

    a2 = client.post(
        "/api/addresses",
        headers=headers,
        json={"label": "Office", "address_line": "2 Indiranagar", "city": "Bengaluru", "lat": 12.98, "lng": 77.64, "is_default": True},
    )
    assert a2.status_code == 201 and a2.json()["is_default"] is True
    a2_id = a2.json()["id"]

    listed = client.get("/api/addresses", headers=headers).json()
    assert len(listed) == 2
    assert sum(1 for a in listed if a["is_default"]) == 1
    assert listed[0]["id"] == a2_id

    # Explicitly switch default back to a1
    sw = client.post(f"/api/addresses/{a1_id}/default", headers=headers)
    assert sw.status_code == 200 and sw.json()["is_default"] is True

    # Update & delete
    patch_resp = client.patch(f"/api/addresses/{a2_id}", headers=headers, json={"label": "Work"})
    assert patch_resp.status_code == 200 and patch_resp.json()["label"] == "Work"

    del_resp = client.delete(f"/api/addresses/{a2_id}", headers=headers)
    assert del_resp.status_code == 204
    assert len(client.get("/api/addresses", headers=headers).json()) == 1


def test_cross_user_access_blocked(client: TestClient) -> None:
    token_a = _mint_token(client, {"diet": "veg", "allergens": [], "city": "Mumbai", "budget": 500})
    token_b = _mint_token(client, {"diet": "nonveg", "allergens": [], "city": "Delhi", "budget": 800})
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    addr_a = client.post(
        "/api/addresses",
        headers=headers_a,
        json={"label": "Home A", "address_line": "Marine Drive", "city": "Mumbai", "lat": 18.94, "lng": 72.82, "is_default": True},
    ).json()
    addr_a_id = addr_a["id"]

    # User B cannot see, read, update, set default, or delete User A's address
    assert client.get("/api/addresses", headers=headers_b).json() == []
    assert client.get(f"/api/addresses/{addr_a_id}", headers=headers_b).status_code == 404
    assert client.patch(f"/api/addresses/{addr_a_id}", headers=headers_b, json={"label": "Hijack"}).status_code == 404
    assert client.post(f"/api/addresses/{addr_a_id}/default", headers=headers_b).status_code == 404
    assert client.delete(f"/api/addresses/{addr_a_id}", headers=headers_b).status_code == 404

    # User A's address remains intact
    assert client.get(f"/api/addresses/{addr_a_id}", headers=headers_a).json()["label"] == "Home A"


def test_empty_patch_rejected_and_budget_null_supported(client: TestClient) -> None:
    token = _mint_token(client, {"diet": "veg", "allergens": ["peanut"], "city": "Pune", "budget": 450})
    headers = {"Authorization": f"Bearer {token}"}

    # Empty PATCH bodies rejected with HTTP 422
    assert client.patch("/api/profile", headers=headers, json={}).status_code == 422
    addr = client.post(
        "/api/addresses",
        headers=headers,
        json={"label": "Home", "address_line": "FC Road", "city": "Pune", "lat": 18.52, "lng": 73.84, "is_default": False},
    ).json()
    assert client.patch(f"/api/addresses/{addr['id']}", headers=headers, json={}).status_code == 422

    # Explicit budget: null clears budget without altering omitted fields
    cleared = client.patch("/api/profile", headers=headers, json={"budget": None})
    assert cleared.status_code == 200
    data = cleared.json()
    assert data["budget"] is None
    assert data["diet"] == "veg"
    assert data["allergens"] == ["peanut"]


def test_concurrent_default_address_changes_serialized(client: TestClient) -> None:
    token_a = _mint_token(client, {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})
    token_b = _mint_token(client, {"diet": "veg", "allergens": [], "city": "Mumbai", "budget": 500})
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    a1 = client.post(
        "/api/addresses",
        headers=headers_a,
        json={"label": "A1", "address_line": "L1", "city": "Bengaluru", "lat": 12.97, "lng": 77.59, "is_default": False},
    ).json()["id"]
    a2 = client.post(
        "/api/addresses",
        headers=headers_a,
        json={"label": "A2", "address_line": "L2", "city": "Bengaluru", "lat": 12.98, "lng": 77.60, "is_default": False},
    ).json()["id"]
    b1 = client.post(
        "/api/addresses",
        headers=headers_b,
        json={"label": "B1", "address_line": "LB", "city": "Mumbai", "lat": 19.07, "lng": 72.87, "is_default": True},
    ).json()["id"]

    barrier = Barrier(2)

    def _switch_default(addr_id: str) -> int:
        barrier.wait()
        thread_client = TestClient(app)
        resp = thread_client.post(f"/api/addresses/{addr_id}/default", headers=headers_a)
        return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_switch_default, a1)
        f2 = pool.submit(_switch_default, a2)
        codes = [f1.result(), f2.result()]

    assert codes == [200, 200]

    # Exactly one committed default address for User A
    a_addrs = client.get("/api/addresses", headers=headers_a).json()
    assert sum(1 for a in a_addrs if a["is_default"]) == 1

    # User B's default address is completely unaffected
    b_addrs = client.get("/api/addresses", headers=headers_b).json()
    assert len(b_addrs) == 1 and b_addrs[0]["id"] == b1 and b_addrs[0]["is_default"] is True


def test_user_row_lock_blocks_independent_session_until_commit(
    auth_test_sessionmaker: sessionmaker[Session],
) -> None:
    from app.routers.profile import _lock_user_row

    # Create target user in its own committed transaction
    with auth_test_sessionmaker.begin() as setup_db:
        user = User(is_eval=True)
        setup_db.add(user)
        setup_db.flush()
        target_user_id = user.id

    session_a = auth_test_sessionmaker()
    b_started = Event()
    b_acquired = Event()
    b_error: list[BaseException] = []
    thread_b: Thread | None = None

    def _session_b_worker() -> None:
        session_b = auth_test_sessionmaker()
        try:
            b_started.set()
            _lock_user_row(session_b, target_user_id)
            b_acquired.set()
            session_b.commit()
        except BaseException as exc:  # pragma: no cover - surfaced in assertion
            b_error.append(exc)
            session_b.rollback()
        finally:
            session_b.close()

    try:
        # Transaction A acquires the SELECT ... FOR UPDATE lock on the user row
        _lock_user_row(session_a, target_user_id)

        thread_b = Thread(target=_session_b_worker, daemon=True)
        thread_b.start()
        assert b_started.wait(timeout=5.0)

        # Transaction B MUST remain blocked while Transaction A holds the lock
        assert not b_acquired.wait(timeout=0.3), "Session B acquired lock before Session A released it"

        # Commit Transaction A; Transaction B must now unblock and acquire the lock
        session_a.commit()
        assert b_acquired.wait(timeout=5.0), "Session B did not unblock after Session A committed"
    finally:
        try:
            if session_a.in_transaction():
                session_a.rollback()
        finally:
            session_a.close()
        if thread_b is not None:
            thread_b.join(timeout=5.0)
            assert not thread_b.is_alive(), "Worker thread B did not terminate cleanly"
        if b_error:
            raise AssertionError(f"Worker thread B raised exception: {b_error[0]!r}") from b_error[0]


def test_db_constraints_enforce_integrity(auth_db: Session) -> None:
    user = User(is_eval=True)
    auth_db.add(user)
    auth_db.flush()

    # Non-SHA-256 plaintext token rejected by DB CHECK constraint
    now = utc_now()
    bad_token = AccessToken(
        user_id=user.id,
        token_hash="plaintext-not-a-sha256-hash",
        created_at=now,
        expires_at=now + timedelta(hours=1),
    )
    auth_db.add(bad_token)
    with pytest.raises(IntegrityError):
        auth_db.flush()
    auth_db.rollback()

    # Invalid diet rejected by DB CHECK constraint
    user2 = User(is_eval=True)
    auth_db.add(user2)
    auth_db.flush()
    auth_db.add(UserProfile(user_id=user2.id, diet="keto", allergens=[], city="Pune", budget=500))
    with pytest.raises(IntegrityError):
        auth_db.flush()
    auth_db.rollback()

    # Two default addresses for same user rejected by partial unique index
    user3 = User(is_eval=True)
    auth_db.add(user3)
    auth_db.flush()
    auth_db.add(
        DeliveryAddress(
            user_id=user3.id, label="A1", address_line="L1", city="Pune", lat=18.52, lng=73.85, is_default=True
        )
    )
    auth_db.flush()
    auth_db.add(
        DeliveryAddress(
            user_id=user3.id, label="A2", address_line="L2", city="Pune", lat=18.53, lng=73.86, is_default=True
        )
    )
    with pytest.raises(IntegrityError):
        auth_db.flush()
    auth_db.rollback()
