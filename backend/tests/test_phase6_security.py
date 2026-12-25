"""Phase 6 adversarial security regression suite (scenarios A–N).

Uses real ES256 ECDSA P-256 keys to produce genuine WebAuthn assertions verified by the
server against SHA-256 RP ID hash, Origin allowlist, UP+UV flags, single-use challenge,
and monotonic sign_count.
"""

from __future__ import annotations

import base64
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import struct
from threading import Barrier
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.auth import utc_now
from app.commerce import CommerceService
from app.config import settings
from app.db import get_db
from app.main import create_app
from app.models import Dish, Order, Restaurant, UserProfile, WebAuthnChallenge
from app.rate_limit import reset_rate_limits
from app.seed import seed_database

ALLOWED_ORIGIN = "http://localhost:5180"


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _make_es256_keypair() -> tuple[ec.EllipticCurvePrivateKey, str]:
    priv = ec.generate_private_key(ec.SECP256R1())
    pub_pem = (
        priv.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode("utf-8")
    )
    return priv, pub_pem


def _sign_webauthn_assertion(
    priv: ec.EllipticCurvePrivateKey,
    *,
    challenge: str,
    origin: str = ALLOWED_ORIGIN,
    rp_id: str = "localhost",
    flags: int = 0x05,  # UP (0x01) | UV (0x04)
    sign_count: int = 1,
    ctype: str = "webauthn.get",
) -> dict[str, str]:
    client_data = json.dumps(
        {"type": ctype, "challenge": challenge, "origin": origin},
        separators=(",", ":"),
    ).encode("utf-8")
    rp_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    auth_data = rp_hash + bytes([flags]) + struct.pack(">I", sign_count)
    signed = auth_data + hashlib.sha256(client_data).digest()
    sig = priv.sign(signed, ec.ECDSA(hashes.SHA256()))
    return {
        "client_data_json": _b64u(client_data),
        "authenticator_data": _b64u(auth_data),
        "signature": _b64u(sig),
    }


def _assert_safe_test_db(app_db_name: str | None, test_db_name: str) -> None:
    if not test_db_name.endswith("_test"):
        raise RuntimeError(f"Refusing non-test DB: {test_db_name!r}")
    if app_db_name and test_db_name == app_db_name:
        raise RuntimeError(f"Refusing app DB: {test_db_name!r}")


@pytest.fixture(scope="module")
def sec_env() -> Generator[dict[str, object], None, None]:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_p6_{uuid4().hex[:12]}_test"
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

        app = create_app(db_session_factory=test_sm)

        def _override_get_db() -> Generator[Session, None, None]:
            db = test_sm()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _override_get_db
        yield {"app": app, "sm": test_sm}
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


@pytest.fixture(autouse=True)
def _reset_limits() -> None:
    reset_rate_limits()


def _register_interactive_with_passkey(app, sm: sessionmaker[Session], email: str):
    c = TestClient(app)
    r = c.post(
        "/api/auth/register",
        headers={"Origin": ALLOWED_ORIGIN},
        json={
            "email": email,
            "password": "CorrectHorseBatteryStaple!99",
            "diet": "nonveg",
            "allergens": [],
            "city": "Bengaluru",
            "budget": 20000,
        },
    )
    assert r.status_code == 201
    data = r.json()
    csrf = data["csrf_token"]
    mcp_tok = data["mcp_token"]
    uid = UUID(data["user_id"])
    headers = {"Origin": ALLOWED_ORIGIN, "X-CSRF-Token": csrf}

    # Add default address using MCP bearer token
    addr_r = c.post(
        "/api/addresses",
        headers={"Authorization": f"Bearer {mcp_tok}"},
        json={"label": "Home", "address_line": "1 MG Rd", "city": "Bengaluru", "lat": 12.97, "lng": 77.59, "is_default": True},
    )
    assert addr_r.status_code == 201

    # Enroll ES256 passkey inside the interactive browser session
    priv, pub_pem = _make_es256_keypair()
    cred_id = f"cred-{uuid4().hex[:12]}"
    reg_opt = c.post("/api/webauthn/register/options", headers=headers)
    assert reg_opt.status_code == 200
    reg_ver = c.post(
        "/api/webauthn/register/verify",
        headers=headers,
        json={
            "challenge": reg_opt.json()["challenge"],
            "credential_id": cred_id,
            "public_key_pem": pub_pem,
        },
    )
    assert reg_ver.status_code == 201
    return c, uid, mcp_tok, csrf, priv, cred_id


def _create_hv_preview(sm: sessionmaker[Session], uid: UUID) -> dict:
    with sm.begin() as db:
        dish = db.query(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id).filter(
            Restaurant.is_open.is_(True), Dish.price >= 300
        ).first()
        assert dish is not None
        prof = db.scalar(select(UserProfile).where(UserProfile.user_id == uid))
        assert prof is not None
        svc = CommerceService(db)
        svc.add_to_cart(uid, prof, dish.id, 8)
        return svc.preview_order(uid, prof)


def test_A_B_C_M_bearer_only_cannot_login_enroll_or_approve(sec_env: dict[str, object]) -> None:
    app = sec_env["app"]
    sm: sessionmaker[Session] = sec_env["sm"]  # type: ignore[assignment]
    c = TestClient(app)

    # Obtain MCP/eval bearer token
    eval_tok = c.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 10000},
    ).json()["token"]
    bearer_h = {"Authorization": f"Bearer {eval_tok}", "Origin": ALLOWED_ORIGIN}

    # (A) Bearer-only client attempting POST /api/session/login gets 403 and NO cookie
    login_r = c.post("/api/session/login", headers=bearer_h)
    assert login_r.status_code == 403
    assert login_r.json()["detail"]["error"]["code"] == "SCOPE_FORBIDDEN"
    assert "tg_session" not in login_r.cookies

    # (C) MCP token cannot enroll passkeys or request approval options
    assert c.post("/api/webauthn/register/options", headers=bearer_h).status_code == 403
    assert c.post("/api/webauthn/approval/options", headers=bearer_h, json={"confirmation_id": str(uuid4())}).status_code == 403

    # (B) Complete bearer-only self-approval attack fails on review, nonce, and approve
    uid = UUID(c.get("/api/profile", headers={"Authorization": f"Bearer {eval_tok}"}).json()["user_id"])
    c.post(
        "/api/addresses",
        headers={"Authorization": f"Bearer {eval_tok}"},
        json={"label": "H", "address_line": "1 St", "city": "Bengaluru", "lat": 12.97, "lng": 77.59, "is_default": True},
    )
    prev = _create_hv_preview(sm, uid)
    cid = prev["confirmation_id"]
    assert c.get(f"/api/orders/confirmations/{cid}/review", headers=bearer_h).status_code == 403
    assert c.post(f"/api/orders/confirmations/{cid}/review-nonce", headers=bearer_h).status_code == 403
    assert c.post("/api/orders/high-value-approval", headers=bearer_h, json={}).status_code == 403

    # (M) /api/eval/token never returns interactive credentials
    ev2 = c.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Pune", "budget": 500})
    assert set(ev2.json().keys()) == {"token"}
    assert "tg_session" not in ev2.cookies


def test_D_E_F_G_H_I_J_K_N_webauthn_csrf_origin_replay_concurrency_and_revocation(
    sec_env: dict[str, object],
) -> None:
    app = sec_env["app"]
    sm: sessionmaker[Session] = sec_env["sm"]  # type: ignore[assignment]

    ca, uid_a, mcp_a, csrf_a, priv_a, cred_a = _register_interactive_with_passkey(
        app, sm, f"alice-{uuid4().hex[:6]}@example.com"
    )
    cb, uid_b, _, csrf_b, _, _ = _register_interactive_with_passkey(
        app, sm, f"bob-{uuid4().hex[:6]}@example.com"
    )
    headers_a = {"Origin": ALLOWED_ORIGIN, "X-CSRF-Token": csrf_a}
    headers_b = {"Origin": ALLOWED_ORIGIN, "X-CSRF-Token": csrf_b}

    prev = _create_hv_preview(sm, uid_a)
    cid = prev["confirmation_id"]
    conf_tok = prev["confirmation_token"]

    # (K) Cross-user access rejected
    assert cb.get(f"/api/orders/confirmations/{cid}/review").status_code == 404
    assert cb.post(f"/api/orders/confirmations/{cid}/review-nonce", headers=headers_b).status_code == 404

    # (F) Missing & invalid CSRF rejected
    assert ca.post(f"/api/orders/confirmations/{cid}/review-nonce", headers={"Origin": ALLOWED_ORIGIN}).status_code == 403
    assert ca.post(f"/api/orders/confirmations/{cid}/review-nonce", headers={"Origin": ALLOWED_ORIGIN, "X-CSRF-Token": "bad"}).status_code == 403

    # (E) Disallowed Origin on state-changing browser endpoint rejected
    assert ca.post(f"/api/orders/confirmations/{cid}/review-nonce", headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf_a}).status_code == 403

    # Issue review + nonce + WebAuthn challenge
    rev = ca.get(f"/api/orders/confirmations/{cid}/review").json()
    nonce = ca.post(f"/api/orders/confirmations/{cid}/review-nonce", headers=headers_a).json()["human_approval_nonce"]
    ch = ca.post("/api/webauthn/approval/options", headers=headers_a, json={"confirmation_id": cid}).json()["challenge"]

    # (E) Wrong WebAuthn origin & wrong RP ID rejected
    bad_orig = _sign_webauthn_assertion(priv_a, challenge=ch, origin="https://evil.example", sign_count=1)
    assert (
        ca.post(
            "/api/orders/high-value-approval",
            headers=headers_a,
            json={
                "confirmation_token": conf_tok,
                "human_approval_nonce": nonce,
                "acknowledged_total": rev["total_amount"],
                "acknowledged_cart_hash": rev["cart_hash"],
                "webauthn_assertion": {"credential_id": cred_a, **bad_orig},
            },
        ).status_code
        == 403
    )

    bad_rp = _sign_webauthn_assertion(priv_a, challenge=ch, rp_id="evil.example", sign_count=1)
    assert (
        ca.post(
            "/api/orders/high-value-approval",
            headers=headers_a,
            json={
                "confirmation_token": conf_tok,
                "human_approval_nonce": nonce,
                "acknowledged_total": rev["total_amount"],
                "acknowledged_cart_hash": rev["cart_hash"],
                "webauthn_assertion": {"credential_id": cred_a, **bad_rp},
            },
        ).status_code
        == 403
    )

    # (D) Missing UV flag (0x01 only) rejected
    no_uv = _sign_webauthn_assertion(priv_a, challenge=ch, flags=0x01, sign_count=1)
    assert (
        ca.post(
            "/api/orders/high-value-approval",
            headers=headers_a,
            json={
                "confirmation_token": conf_tok,
                "human_approval_nonce": nonce,
                "acknowledged_total": rev["total_amount"],
                "acknowledged_cart_hash": rev["cart_hash"],
                "webauthn_assertion": {"credential_id": cred_a, **no_uv},
            },
        ).status_code
        == 403
    )

    # (H) Different acknowledged_total rejected
    valid_assertion = _sign_webauthn_assertion(priv_a, challenge=ch, sign_count=1)
    assert (
        ca.post(
            "/api/orders/high-value-approval",
            headers=headers_a,
            json={
                "confirmation_token": conf_tok,
                "human_approval_nonce": nonce,
                "acknowledged_total": "1.00",
                "acknowledged_cart_hash": rev["cart_hash"],
                "webauthn_assertion": {"credential_id": cred_a, **valid_assertion},
            },
        ).status_code
        == 422
    )

    # Valid approval succeeds
    ok_payload = {
        "confirmation_token": conf_tok,
        "human_approval_nonce": nonce,
        "acknowledged_total": rev["total_amount"],
        "acknowledged_cart_hash": rev["cart_hash"],
        "webauthn_assertion": {"credential_id": cred_a, **valid_assertion},
    }
    ok_resp = ca.post("/api/orders/high-value-approval", headers=headers_a, json=ok_payload)
    assert ok_resp.status_code == 200
    hv_tok = ok_resp.json()["high_value_approval_token"]

    # (G) Replayed approval assertion rejected
    assert ca.post("/api/orders/high-value-approval", headers=headers_a, json=ok_payload).status_code in (403, 409)

    # (J) Concurrent placement with valid tokens creates exact 1 order
    barrier = Barrier(2)

    def _place(key: str) -> str:
        barrier.wait()
        with sm() as db:
            try:
                p = db.scalar(select(UserProfile).where(UserProfile.user_id == uid_a))
                assert p is not None
                res = CommerceService(db).place_order(uid_a, p, conf_tok, key, hv_tok)
                db.commit()
                return f"OK:{res['order_id']}"
            except Exception:
                db.rollback()
                return "ERR"

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_place, "p6-c1")
        f2 = pool.submit(_place, "p6-c2")
        outcomes = sorted([f1.result(), f2.result()])
    assert outcomes[0] == "ERR" and outcomes[1].startswith("OK:")
    with sm() as db:
        assert db.scalar(select(func.count()).select_from(Order).where(Order.user_id == uid_a)) == 1

    # (I) Expired WebAuthn challenge rejected
    prev2 = _create_hv_preview(sm, uid_a)
    cid2 = prev2["confirmation_id"]
    ch2 = ca.post("/api/webauthn/approval/options", headers=headers_a, json={"confirmation_id": cid2}).json()["challenge"]
    with sm.begin() as db:
        row = db.scalar(select(WebAuthnChallenge).where(WebAuthnChallenge.confirmation_id == UUID(cid2)))
        assert row is not None
        row.created_at = utc_now() - timedelta(minutes=5)
        row.expires_at = utc_now() - timedelta(minutes=1)
    nonce2 = ca.post(f"/api/orders/confirmations/{cid2}/review-nonce", headers=headers_a).json()["human_approval_nonce"]
    rev2 = ca.get(f"/api/orders/confirmations/{cid2}/review").json()
    assert (
        ca.post(
            "/api/orders/high-value-approval",
            headers=headers_a,
            json={
                "confirmation_token": prev2["confirmation_token"],
                "human_approval_nonce": nonce2,
                "acknowledged_total": rev2["total_amount"],
                "acknowledged_cart_hash": rev2["cart_hash"],
                "webauthn_assertion": {"credential_id": cred_a, **_sign_webauthn_assertion(priv_a, challenge=ch2, sign_count=2)},
            },
        ).status_code
        == 403
    )

    # (N) Session rotation & revocation immediately invalidate old session
    rot = ca.post("/api/session/rotate", headers=headers_a)
    assert rot.status_code == 200
    new_csrf = rot.json()["csrf_token"]
    assert new_csrf != csrf_a
    assert ca.post("/api/session/logout", headers={"Origin": ALLOWED_ORIGIN, "X-CSRF-Token": new_csrf}).status_code == 204
    assert ca.get("/api/session/me").status_code == 403


def test_login_browser_returns_scoped_mcp_token_and_user_handle_contract(
    sec_env: dict[str, object],
) -> None:
    app = sec_env["app"]
    sm: sessionmaker[Session] = sec_env["sm"]  # type: ignore[assignment]
    email = f"returning-{uuid4().hex[:6]}@example.com"
    password = "CorrectHorseBatteryStaple!99"

    _, uid, _, _, priv, cred_id = _register_interactive_with_passkey(app, sm, email)

    # Returning login via /api/auth/login-browser issues fresh scoped mcp_token
    client = TestClient(app)
    login_r = client.post(
        "/api/auth/login-browser",
        headers={"Origin": ALLOWED_ORIGIN},
        json={"email": email, "password": password},
    )
    assert login_r.status_code == 200
    login_data = login_r.json()
    csrf = login_data["csrf_token"]
    mcp_tok = login_data["mcp_token"]
    assert isinstance(mcp_tok, str) and len(mcp_tok) >= 32

    # Returned mcp_token works for bearer-scoped profile read but CANNOT mint a browser session
    assert client.get("/api/profile", headers={"Authorization": f"Bearer {mcp_tok}"}).status_code == 200
    fresh_bearer = TestClient(app)
    sess_attempt = fresh_bearer.post(
        "/api/session/login",
        headers={"Authorization": f"Bearer {mcp_tok}", "Origin": ALLOWED_ORIGIN},
    )
    assert sess_attempt.status_code == 403
    assert sess_attempt.json()["detail"]["error"]["code"] == "SCOPE_FORBIDDEN"
    assert "tg_session" not in sess_attempt.cookies

    # Verify optional user_handle (string and None) is accepted on WebAuthnAssertionPayload,
    # and extra unknown fields are strictly rejected with 422.
    headers = {"Origin": ALLOWED_ORIGIN, "X-CSRF-Token": csrf}

    # Case 1: user_handle as base64url string
    prev1 = _create_hv_preview(sm, uid)
    cid1 = prev1["confirmation_id"]
    rev1 = client.get(f"/api/orders/confirmations/{cid1}/review").json()
    nonce1 = client.post(f"/api/orders/confirmations/{cid1}/review-nonce", headers=headers).json()["human_approval_nonce"]
    ch1 = client.post("/api/webauthn/approval/options", headers=headers, json={"confirmation_id": cid1}).json()["challenge"]
    ok_with_handle = client.post(
        "/api/orders/high-value-approval",
        headers=headers,
        json={
            "confirmation_token": prev1["confirmation_token"],
            "human_approval_nonce": nonce1,
            "acknowledged_total": rev1["total_amount"],
            "acknowledged_cart_hash": rev1["cart_hash"],
            "webauthn_assertion": {
                "credential_id": cred_id,
                **_sign_webauthn_assertion(priv, challenge=ch1, sign_count=1),
                "user_handle": _b64u(str(uid).encode("utf-8")),
            },
        },
    )
    assert ok_with_handle.status_code == 200

    # Case 2: user_handle explicitly None + extra field rejected first
    prev2 = _create_hv_preview(sm, uid)
    cid2 = prev2["confirmation_id"]
    rev2 = client.get(f"/api/orders/confirmations/{cid2}/review").json()
    nonce2 = client.post(f"/api/orders/confirmations/{cid2}/review-nonce", headers=headers).json()["human_approval_nonce"]
    ch2 = client.post("/api/webauthn/approval/options", headers=headers, json={"confirmation_id": cid2}).json()["challenge"]
    assertion2 = _sign_webauthn_assertion(priv, challenge=ch2, sign_count=2)

    bad_extra = client.post(
        "/api/orders/high-value-approval",
        headers=headers,
        json={
            "confirmation_token": prev2["confirmation_token"],
            "human_approval_nonce": nonce2,
            "acknowledged_total": rev2["total_amount"],
            "acknowledged_cart_hash": rev2["cart_hash"],
            "webauthn_assertion": {
                "credential_id": cred_id,
                **assertion2,
                "user_handle": None,
                "extra_field": "nope",
            },
        },
    )
    assert bad_extra.status_code == 422

    ok_null_handle = client.post(
        "/api/orders/high-value-approval",
        headers=headers,
        json={
            "confirmation_token": prev2["confirmation_token"],
            "human_approval_nonce": nonce2,
            "acknowledged_total": rev2["total_amount"],
            "acknowledged_cart_hash": rev2["cart_hash"],
            "webauthn_assertion": {
                "credential_id": cred_id,
                **assertion2,
                "user_handle": None,
            },
        },
    )
    assert ok_null_handle.status_code == 200
