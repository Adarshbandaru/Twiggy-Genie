"""Focused tests for Phase 7.3 single-origin SPA/MCP routing, CORS, prod config, and safe seeding."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, settings
from app.main import create_app
from app.mcp_server import is_mcp_path
from app.models import Dish, Restaurant, User
from app.seed import ensure_catalog_seeded


def _make_fake_dist(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    assets = dist / "assets"
    assets.mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Twiggy SPA</title>", encoding="utf-8")
    (assets / "app.js").write_text("console.log('ok');", encoding="utf-8")
    return dist


def test_is_mcp_path_boundary() -> None:
    assert is_mcp_path("/mcp") is True
    assert is_mcp_path("/mcp/") is True
    assert is_mcp_path("/mcp/messages") is True
    assert is_mcp_path("/mcp-evil") is False
    assert is_mcp_path("/mcp2") is False
    assert is_mcp_path("/") is False
    assert is_mcp_path("/api/chat/stream") is False


def test_spa_assets_mcp_boundary_and_cors(tmp_path: Path) -> None:
    dist = _make_fake_dist(tmp_path)
    prod_origin = "https://twiggy-genie.up.railway.app"
    app = create_app(
        allowed_hosts=["testserver", "localhost:*", "127.0.0.1:*"],
        allowed_origins=[prod_origin],
        frontend_dist_dir=dist,
    )
    client = TestClient(app)

    # 1. Unauthenticated frontend root & client-side SPA routes work without MCP bearer auth.
    r_root = client.get("/")
    assert r_root.status_code == 200
    assert "text/html" in r_root.headers["content-type"]
    assert "Twiggy SPA" in r_root.text

    r_spa = client.get("/explore")
    assert r_spa.status_code == 200
    assert "Twiggy SPA" in r_spa.text

    # 2. Static assets served cleanly without MCP bearer auth; missing assets return 404 JSON.
    r_asset = client.get("/assets/app.js")
    assert r_asset.status_code == 200
    assert "console.log('ok');" in r_asset.text

    r_missing_asset = client.get("/assets/missing.js")
    assert r_missing_asset.status_code == 404
    assert "application/json" in r_missing_asset.headers["content-type"]

    # Path traversal rejected with 404 (never serves files outside dist_root).
    assert client.get("/../secret.txt").status_code == 404

    # 3. /mcp and /mcp/* strictly require bearer authentication across HTTP methods.
    for path in ("/mcp", "/mcp/", "/mcp/subpath"):
        for method in ("get", "post", "delete"):
            resp = getattr(client, method)(path)
            assert resp.status_code == 401, f"Expected 401 for {method.upper()} {path}, got {resp.status_code}"
            assert resp.json()["error"]["code"] == "UNAUTHORIZED"

    # 4. /mcp-evil does NOT inherit MCP auth (not 401), does NOT bypass to MCP, and does NOT serve SPA HTML.
    r_evil = client.get("/mcp-evil")
    assert r_evil.status_code == 404
    assert "application/json" in r_evil.headers["content-type"]

    r_evil_post = client.post("/mcp-evil")
    assert r_evil_post.status_code == 404

    # 5. SPA fallback never intercepts API, health subpaths, or mutating requests.
    assert client.get("/api/nonexistent").status_code == 404
    assert "application/json" in client.get("/api/nonexistent").headers["content-type"]
    assert client.post("/explore").status_code == 404
    assert client.get("/health/extra").status_code == 404
    r_sse_get = client.get("/api/chat/stream")
    assert r_sse_get.status_code in (404, 405)
    assert "application/json" in r_sse_get.headers["content-type"]
    # Real POST SSE route is still matched (requires bearer auth, never swallowed by fallback).
    assert client.post("/api/chat/stream", json={"message": "hi"}).status_code in (401, 403)

    # 6. Env/argument-driven CORS allows configured prod origin and rejects localhost when not listed.
    pre_ok = client.options(
        "/api/eval/token",
        headers={"Origin": prod_origin, "Access-Control-Request-Method": "POST"},
    )
    assert pre_ok.headers.get("access-control-allow-origin") == prod_origin

    pre_bad = client.options(
        "/api/eval/token",
        headers={"Origin": "http://localhost:5180", "Access-Control-Request-Method": "POST"},
    )
    assert pre_bad.headers.get("access-control-allow-origin") is None


def test_production_config_validation() -> None:
    valid = Settings(
        app_env="production",
        database_url="postgresql+psycopg://u:p@db:5432/twiggy",
        cookie_secure=True,
        browser_allowed_origins="https://twiggy.example.com",
        webauthn_rp_id="twiggy.example.com",
        webauthn_allowed_origins="https://twiggy.example.com",
        internal_mcp_url="http://127.0.0.1:8080/mcp",
        mcp_allowed_hosts="twiggy.example.com,127.0.0.1:*",
    )
    valid.validate_production_config()

    bad_cookie = valid.model_copy(update={"cookie_secure": False})
    with pytest.raises(ValueError, match="COOKIE_SECURE"):
        bad_cookie.validate_production_config()

    bad_cors = valid.model_copy(update={"browser_allowed_origins": "*"})
    with pytest.raises(ValueError, match="wildcard"):
        bad_cors.validate_production_config()

    bad_rp = valid.model_copy(update={"webauthn_rp_id": ""})
    with pytest.raises(ValueError, match="WEBAUTHN_RP_ID"):
        bad_rp.validate_production_config()

    bad_mcp_url = valid.model_copy(update={"internal_mcp_url": "ftp://bad"})
    with pytest.raises(ValueError, match="INTERNAL_MCP_URL"):
        bad_mcp_url.validate_production_config()


def _assert_safe_test_db(app_db_name: str | None, test_db_name: str) -> None:
    if not test_db_name.endswith("_test"):
        raise RuntimeError(f"Refusing non-test DB: {test_db_name!r}")
    if app_db_name and test_db_name == app_db_name:
        raise RuntimeError(f"Refusing app DB: {test_db_name!r}")


@pytest.fixture
def isolated_empty_db() -> Generator[sessionmaker[Session], None, None]:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_deploy_{uuid4().hex[:12]}_test"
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
        yield sessionmaker(bind=test_engine, autocommit=False, autoflush=False, future=True)
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


def test_ensure_catalog_seeded_idempotent_and_fails_on_partial(
    isolated_empty_db: sessionmaker[Session],
) -> None:
    # 1. Empty DB seeds exactly 120 restaurants and 3,000 dishes.
    with isolated_empty_db.begin() as db:
        first = ensure_catalog_seeded(db)
        assert first == {"restaurants": 120, "dishes": 3000, "action": "seeded"}

    # Insert a transactional user row to prove repeated initialization never touches it.
    with isolated_empty_db.begin() as db:
        u = User(is_eval=True)
        db.add(u)
        db.flush()
        user_id = u.id

    # 2. Second run skips writes completely and preserves user data.
    with isolated_empty_db.begin() as db:
        second = ensure_catalog_seeded(db)
        assert second == {"restaurants": 120, "dishes": 3000, "action": "skipped"}
        assert db.get(User, user_id) is not None

    # 3. Partial/corrupted catalog fails closed instead of silently overwriting.
    with isolated_empty_db.begin() as db:
        db.execute(text("DELETE FROM dishes WHERE id = 'D3000'"))

    with pytest.raises(RuntimeError, match="Unexpected partial catalog state"):
        with isolated_empty_db.begin() as db:
            ensure_catalog_seeded(db)

    with isolated_empty_db() as db:
        assert db.scalar(select(func.count()).select_from(Restaurant)) == 120
        assert db.scalar(select(func.count()).select_from(Dish)) == 2999
