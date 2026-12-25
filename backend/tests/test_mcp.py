"""Real Streamable HTTP MCP client interoperability & security tests (Phase 3 remediation).

Runs the actual FastAPI + FastMCP ASGI app over TCP against a unique disposable
PostgreSQL database and connects using the official MCP SDK streamablehttp_client.
"""

from __future__ import annotations

import asyncio
from collections.abc import Generator
from datetime import timedelta
import json
import logging
from pathlib import Path
import socket
import threading
import time
from uuid import uuid4

from alembic import command
from alembic.config import Config
import httpx
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
import uvicorn

from app.auth import hash_token, utc_now
from app.caveats import POSSIBLE_UNLISTED_GLUTEN_IDS
from app.config import settings
from app.db import get_db
from app.main import create_app
from app.models import AccessToken
from app.seed import seed_database


def _assert_safe_test_db(app_db_name: str | None, test_db_name: str) -> None:
    if not test_db_name.endswith("_test"):
        raise RuntimeError(f"Refusing non-test DB: {test_db_name!r}")
    if app_db_name and test_db_name == app_db_name:
        raise RuntimeError(f"Refusing app DB: {test_db_name!r}")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def mcp_env() -> Generator[dict[str, object], None, None]:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_mcp_{uuid4().hex[:12]}_test"
    _assert_safe_test_db(app_url.database, disposable_db)

    admin_url = app_url.set(database="postgres")
    test_url = app_url.set(database=disposable_db)
    test_url_str = test_url.render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    test_engine = None
    created = False
    server = None
    thread = None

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

        port = _free_port()
        # DNS rebinding protection stays ENABLED; explicitly allow only local test host/origin.
        test_app = create_app(
            db_session_factory=test_sm,
            allowed_hosts=[f"127.0.0.1:{port}", f"localhost:{port}"],
            allowed_origins=[f"http://127.0.0.1:{port}", f"http://localhost:{port}"],
        )

        def _override_get_db() -> Generator[Session, None, None]:
            db = test_sm()
            try:
                yield db
            finally:
                db.close()

        test_app.dependency_overrides[get_db] = _override_get_db

        uv_cfg = uvicorn.Config(test_app, host="127.0.0.1", port=port, log_level="warning")
        server = uvicorn.Server(uv_cfg)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()

        base_url = f"http://127.0.0.1:{port}"
        deadline = time.time() + 10.0
        while time.time() < deadline:
            try:
                if httpx.get(f"{base_url}/health", timeout=1.0).status_code == 200:
                    break
            except Exception:
                time.sleep(0.05)
        else:
            raise RuntimeError("MCP test server failed to start")

        yield {
            "base_url": base_url,
            "mcp_url": f"{base_url}/mcp",
            "port": port,
            "sessionmaker": test_sm,
        }
    finally:
        server_stopped = True
        if server is not None:
            server.should_exit = True
        if thread is not None:
            thread.join(timeout=10.0)
            if thread.is_alive():
                server_stopped = False
        if not server_stopped:
            raise RuntimeError(
                f"MCP test server thread failed to stop; skipping disposal/drop of {disposable_db}"
            )
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


def _mint(base_url: str, diet: str, allergens: list[str], city: str, budget: int = 500) -> str:
    resp = httpx.post(
        f"{base_url}/api/eval/token",
        json={"diet": diet, "allergens": allergens, "city": city, "budget": budget},
        timeout=5.0,
    )
    assert resp.status_code == 200
    return resp.json()["token"]


def _parse_tool_json(result: object) -> dict:
    structured = getattr(result, "structuredContent", None)
    if isinstance(structured, dict):
        return structured
    content = getattr(result, "content", [])
    assert content, "Expected non-empty MCP tool content"
    return json.loads(content[0].text)


def _init_payload() -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1.0"},
        },
    }


def test_mcp_auth_post_get_delete_and_token_states(
    mcp_env: dict[str, object], caplog: pytest.LogCaptureFixture
) -> None:
    base_url = str(mcp_env["base_url"])
    mcp_url = str(mcp_env["mcp_url"])
    sm: sessionmaker[Session] = mcp_env["sessionmaker"]  # type: ignore[assignment]
    headers_base = {"Accept": "application/json, text/event-stream"}
    bad_secret = "totally-invalid-secret-token-value-12345"

    # Missing & invalid token rejected across POST, GET, and DELETE
    with caplog.at_level(logging.INFO):
        assert httpx.post(mcp_url, json=_init_payload(), headers=headers_base, timeout=5.0).status_code == 401
        assert httpx.get(mcp_url, headers=headers_base, timeout=5.0).status_code == 401
        assert httpx.delete(mcp_url, headers=headers_base, timeout=5.0).status_code == 401

        bad_headers = {**headers_base, "Authorization": f"Bearer {bad_secret}"}
        assert httpx.post(mcp_url, json=_init_payload(), headers=bad_headers, timeout=5.0).status_code == 401
        assert httpx.get(mcp_url, headers=bad_headers, timeout=5.0).status_code == 401
        assert httpx.delete(mcp_url, headers=bad_headers, timeout=5.0).status_code == 401

    assert bad_secret not in caplog.text

    # Expired token rejected on POST
    expired_tok = _mint(base_url, "veg", [], "Bengaluru")
    with sm.begin() as db:
        row = db.scalar(select(AccessToken).where(AccessToken.token_hash == hash_token(expired_tok)))
        assert row is not None
        row.created_at = utc_now() - timedelta(hours=2)
        row.expires_at = utc_now() - timedelta(hours=1)
    assert (
        httpx.post(
            mcp_url,
            json=_init_payload(),
            headers={**headers_base, "Authorization": f"Bearer {expired_tok}"},
            timeout=5.0,
        ).status_code
        == 401
    )

    # Revoked token rejected on POST
    revoked_tok = _mint(base_url, "veg", [], "Bengaluru")
    with sm.begin() as db:
        row = db.scalar(select(AccessToken).where(AccessToken.token_hash == hash_token(revoked_tok)))
        assert row is not None
        row.revoked_at = utc_now()
    assert (
        httpx.post(
            mcp_url,
            json=_init_payload(),
            headers={**headers_base, "Authorization": f"Bearer {revoked_tok}"},
            timeout=5.0,
        ).status_code
        == 401
    )


def test_mcp_transport_security_host_and_origin_validation(mcp_env: dict[str, object]) -> None:
    base_url = str(mcp_env["base_url"])
    mcp_url = str(mcp_env["mcp_url"])
    port = int(mcp_env["port"])  # type: ignore[arg-type]
    tok = _mint(base_url, "veg", [], "Bengaluru")
    common = {
        "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {tok}",
    }

    # Allowed Host + allowed Origin succeeds
    ok_resp = httpx.post(
        mcp_url,
        json=_init_payload(),
        headers={**common, "Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}"},
        timeout=5.0,
    )
    assert ok_resp.status_code == 200

    # Spoofed Host rejected (DNS rebinding protection enabled)
    bad_host = httpx.post(
        mcp_url,
        json=_init_payload(),
        headers={**common, "Host": "evil.example"},
        timeout=5.0,
    )
    assert bad_host.status_code in (400, 421)

    # Spoofed Origin rejected
    bad_origin = httpx.post(
        mcp_url,
        json=_init_payload(),
        headers={**common, "Host": f"127.0.0.1:{port}", "Origin": "https://evil.example"},
        timeout=5.0,
    )
    assert bad_origin.status_code in (400, 403)


def test_mcp_concurrent_clients_isolation_and_untrusted_catalog_markers(
    mcp_env: dict[str, object], caplog: pytest.LogCaptureFixture
) -> None:
    base_url = str(mcp_env["base_url"])
    mcp_url = str(mcp_env["mcp_url"])

    token_a = _mint(base_url, diet="jain", allergens=["gluten"], city="Bengaluru", budget=500)
    token_b = _mint(base_url, diet="nonveg", allergens=[], city="Hyderabad", budget=800)

    async def _user_a_flow() -> None:
        async with streamablehttp_client(
            mcp_url, headers={"Authorization": f"Bearer {token_a}"}
        ) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                init_res = await session.initialize()
                assert init_res.serverInfo.name == "twiggy-genie"

                tools_res = await session.list_tools()
                assert {t.name for t in tools_res.tools} == {
                    "search_restaurants",
                    "get_menu",
                    "add_to_cart",
                    "view_cart",
                    "preview_order",
                    "place_order",
                    "track_order",
                    "cancel_order",
                }

                search_res = await session.call_tool("search_restaurants", {})
                assert not search_res.isError
                search_data = _parse_tool_json(search_res)
                assert search_data["city"] == "Bengaluru"
                assert search_data["count"] == 18
                for r in search_data["restaurants"]:
                    assert r["city"] == "Bengaluru" and r["is_open"]
                    assert "untrusted_description" in r
                    assert r["data_trust"] == "untrusted_catalog_text"

                menu_res = await session.call_tool("get_menu", {"restaurant_id": "R007"})
                assert not menu_res.isError
                menu_data = _parse_tool_json(menu_res)
                assert menu_data["applied_diet"] == "jain"
                assert menu_data["applied_exclude_allergens"] == ["gluten"]
                assert menu_data["allergens_verified"] is False
                assert "untrusted_description" in menu_data
                assert menu_data["data_trust"] == "untrusted_catalog_text"
                for d in menu_data["dishes"]:
                    assert d["veg_type"] == "veg"
                    assert d["jain_friendly"] is True
                    assert len(d["allergens"]) > 0
                    assert "gluten" not in d["allergens"]
                    assert d["id"] not in POSSIBLE_UNLISTED_GLUTEN_IDS
                    assert d["name_trust"] == "untrusted_catalog_text"
                    assert d["data_trust"] == "untrusted_catalog_text"

                # Attempt to loosen profile diet or drop profile allergens
                loosen = await session.call_tool("get_menu", {"restaurant_id": "R007", "diet": "nonveg"})
                assert loosen.isError is True

                drop_allergen = await session.call_tool(
                    "get_menu", {"restaurant_id": "R007", "exclude_allergens": []}
                )
                drop_data = _parse_tool_json(drop_allergen)
                assert drop_data["applied_exclude_allergens"] == ["gluten"]

                # Invalid tool arguments return MCP errors
                assert (await session.call_tool("get_menu", {"restaurant_id": "BAD"})).isError is True
                assert (await session.call_tool("search_restaurants", {"city": "Atlantis"})).isError is True

    async def _user_b_flow() -> None:
        async with streamablehttp_client(
            mcp_url, headers={"Authorization": f"Bearer {token_b}"}
        ) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                search_b = await session.call_tool("search_restaurants", {})
                assert not search_b.isError
                data_b = _parse_tool_json(search_b)
                assert data_b["city"] == "Hyderabad"
                assert data_b["count"] == 19

                menu_b = await session.call_tool("get_menu", {"restaurant_id": "R001"})
                assert not menu_b.isError
                menu_b_data = _parse_tool_json(menu_b)
                assert menu_b_data["applied_diet"] == "nonveg"
                assert menu_b_data["applied_exclude_allergens"] == []
                assert menu_b_data["count"] == 25
                assert all(d["name_trust"] == "untrusted_catalog_text" for d in menu_b_data["dishes"])

    async def _run_concurrent() -> None:
        await asyncio.gather(_user_a_flow(), _user_b_flow())

    with caplog.at_level(logging.INFO):
        asyncio.run(_run_concurrent())

    assert token_a not in caplog.text
    assert token_b not in caplog.text
