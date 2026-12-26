"""Focused tests for Stage 1 security hardening (S1 headers, S2 rate limits, S3 prod config/docs)."""

from __future__ import annotations

from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, settings
from app.db import get_db
from app.main import create_app
from app.rate_limit import reset_rate_limits
from app.seed import seed_database


@pytest.fixture(autouse=True)
def _clean_limits() -> Generator[None, None, None]:
    reset_rate_limits()
    yield
    reset_rate_limits()


def _assert_base_security_headers(headers) -> None:
    assert headers.get("x-content-type-options") == "nosniff"
    assert headers.get("x-frame-options") == "DENY"
    assert headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert headers.get("permissions-policy") == "camera=(), microphone=(), geolocation=()"
    csp = headers.get("content-security-policy", "")
    assert "script-src 'self'" in csp
    assert "script-src 'self' 'unsafe-inline'" not in csp
    assert "unsafe-eval" not in csp
    assert "frame-ancestors 'none'" in csp


def test_S1_security_headers_and_S3_docs_toggle_prod_vs_dev(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><title>TG</title>", encoding="utf-8")

    # Development: baseline headers present, HSTS absent, OpenAPI docs enabled
    dev_app = create_app(frontend_dist_dir=dist, app_env="development")
    dev_client = TestClient(dev_app)
    for path in ("/", "/health", "/mcp-evil"):
        r = dev_client.get(path)
        _assert_base_security_headers(r.headers)
        assert "strict-transport-security" not in r.headers
    r_mcp_401 = dev_client.post("/mcp")
    assert r_mcp_401.status_code == 401
    _assert_base_security_headers(r_mcp_401.headers)
    assert dev_client.get("/docs").status_code == 200
    assert dev_client.get("/redoc").status_code == 200
    assert dev_client.get("/openapi.json").status_code == 200

    # Production: baseline headers + HSTS (without includeSubDomains), OpenAPI docs disabled
    prod_app = create_app(
        frontend_dist_dir=dist,
        app_env="production",
        allowed_origins=["https://twiggy.example.com"],
    )
    prod_client = TestClient(prod_app)
    for path in ("/", "/health", "/mcp-evil"):
        r = prod_client.get(path)
        _assert_base_security_headers(r.headers)
        assert r.headers.get("strict-transport-security") == "max-age=31536000"
        assert "includeSubDomains" not in r.headers.get("strict-transport-security", "")
    r_prod_401 = prod_client.post("/mcp")
    assert r_prod_401.status_code == 401
    assert r_prod_401.headers.get("strict-transport-security") == "max-age=31536000"
    assert prod_client.get("/docs").status_code == 404
    assert prod_client.get("/redoc").status_code == 404
    assert prod_client.get("/openapi.json").status_code == 404


def test_S3_production_config_requires_https_origins() -> None:
    valid = Settings(
        app_env="production",
        database_url="postgresql+psycopg://u:p@db:5432/twiggy",
        cookie_secure=True,
        browser_allowed_origins="https://twiggy.example.com",
        webauthn_rp_id="twiggy.example.com",
        webauthn_allowed_origins="https://twiggy.example.com",
        internal_mcp_url="http://127.0.0.1:8000/mcp",
        mcp_allowed_hosts="twiggy.example.com,127.0.0.1:*",
    )
    valid.validate_production_config()

    bad_browser_http = valid.model_copy(update={"browser_allowed_origins": "http://twiggy.example.com"})
    with pytest.raises(ValueError, match="BROWSER_ALLOWED_ORIGINS.*https://"):
        bad_browser_http.validate_production_config()

    bad_webauthn_http = valid.model_copy(update={"webauthn_allowed_origins": "http://twiggy.example.com"})
    with pytest.raises(ValueError, match="WEBAUTHN_ALLOWED_ORIGINS.*https://"):
        bad_webauthn_http.validate_production_config()


def _assert_safe_test_db(app_db_name: str | None, test_db_name: str) -> None:
    if not test_db_name.endswith("_test"):
        raise RuntimeError(f"Refusing non-test DB: {test_db_name!r}")
    if app_db_name and test_db_name == app_db_name:
        raise RuntimeError(f"Refusing app DB: {test_db_name!r}")


@pytest.fixture(scope="module")
def rl_env() -> Generator[object, None, None]:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_s1_{uuid4().hex[:12]}_test"
    _assert_safe_test_db(app_url.database, disposable_db)

    admin_url = app_url.set(database="postgres")
    test_url = app_url.set(database=disposable_db)
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    test_engine = None
    created = False
    try:
        with admin_engine.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{disposable_db}"'))
            created = True

        ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
        cfg = Config(str(ini_path))
        cfg.set_main_option("sqlalchemy.url", test_url.render_as_string(hide_password=False))
        command.upgrade(cfg, "head")

        test_engine = create_engine(test_url, future=True)
        test_sm = sessionmaker(bind=test_engine, autocommit=False, autoflush=False, future=True)
        with test_sm.begin() as db:
            seed_database(db)

        app = create_app(db_session_factory=test_sm, allowed_hosts=["testserver", "127.0.0.1:*", "localhost:*"])

        def _override_get_db() -> Generator[Session, None, None]:
            db = test_sm()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _override_get_db
        yield app
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


def test_S2_rate_limits_spoofed_xff_auth_before_limit_and_reset(rl_env) -> None:
    payload = {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}
    with TestClient(rl_env) as client:
        # 60 eval/token calls succeed; 61st returns 429 even with spoofed X-Forwarded-For header!
        for i in range(60):
            r = client.post("/api/eval/token", json=payload, headers={"X-Forwarded-For": f"10.0.0.{i}"})
            assert r.status_code == 200
        r_limited = client.post("/api/eval/token", json=payload, headers={"X-Forwarded-For": "203.0.113.99"})
        assert r_limited.status_code == 429
        assert r_limited.json()["detail"]["error"]["code"] == "RATE_LIMITED"

        # Reset restores capacity immediately
        reset_rate_limits()
        tok = client.post("/api/eval/token", json=payload).json()["token"]

        # Unauthenticated /mcp returns 401 and does NOT consume user's rate budget
        for _ in range(5):
            assert client.post("/mcp").status_code == 401

        # Concurrent /mcp requests are thread-safe and capped at 120/min per authenticated user
        def _hit_mcp(_: int) -> int:
            return client.post(
                "/mcp",
                headers={
                    "Authorization": f"Bearer {tok}",
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                },
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            ).status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(_hit_mcp, range(125)))
        assert statuses.count(429) == 5
        assert statuses.count(200) == 120

        # SSE /api/chat/stream rate-limits once per HTTP request (30/min per user), not per SSE event
        reset_rate_limits()
        sse_statuses = [
            client.post(
                "/api/chat/stream",
                headers={"Authorization": f"Bearer {tok}"},
                json={"message": "hi", "history": []},
            ).status_code
            for _ in range(31)
        ]
        assert sse_statuses[:30] == [200] * 30
        assert sse_statuses[30] == 429
