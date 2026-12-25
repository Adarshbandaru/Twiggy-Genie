"""Real TCP Streamable HTTP MCP integration tests for all 6 commerce tools (Phase 4 remediation)."""

from __future__ import annotations

import asyncio
from collections.abc import Generator
from datetime import timedelta
import json
from pathlib import Path
import socket
import threading
import time
from uuid import UUID, uuid4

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
from app.commerce import CommerceService
from app.config import settings
from app.db import get_db
from app.main import create_app
from app.models import Dish, OrderConfirmation, Restaurant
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


def _parse(result: object) -> dict:
    structured = getattr(result, "structuredContent", None)
    if isinstance(structured, dict):
        return structured
    return json.loads(getattr(result, "content")[0].text)


@pytest.fixture(scope="module")
def mcp_comm_env() -> Generator[dict[str, object], None, None]:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_mcpc_{uuid4().hex[:12]}_test"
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
            raise RuntimeError("MCP commerce test server failed to start")

        yield {"base_url": base_url, "mcp_url": f"{base_url}/mcp", "sm": test_sm}
    finally:
        server_stopped = True
        if server is not None:
            server.should_exit = True
        if thread is not None:
            thread.join(timeout=10.0)
            if thread.is_alive():
                server_stopped = False
        if not server_stopped:
            raise RuntimeError(f"Server failed to stop; skipping drop of {disposable_db}")
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


def _setup_user(base_url: str, diet: str, allergens: list[str], city: str = "Bengaluru", budget: int = 5000) -> tuple[str, str]:
    tok = httpx.post(
        f"{base_url}/api/eval/token",
        json={"diet": diet, "allergens": allergens, "city": city, "budget": budget},
        timeout=5.0,
    ).json()["token"]
    headers = {"Authorization": f"Bearer {tok}"}
    uid = httpx.get(f"{base_url}/api/profile", headers=headers, timeout=5.0).json()["user_id"]
    addr = httpx.post(
        f"{base_url}/api/addresses",
        headers=headers,
        json={"label": "Home", "address_line": "10 MG Rd", "city": city, "lat": 12.97, "lng": 77.59, "is_default": True},
        timeout=5.0,
    )
    assert addr.status_code == 201
    return tok, uid


def test_real_mcp_commerce_end_to_end_and_security(mcp_comm_env: dict[str, object]) -> None:
    base_url = str(mcp_comm_env["base_url"])
    mcp_url = str(mcp_comm_env["mcp_url"])
    sm: sessionmaker[Session] = mcp_comm_env["sm"]  # type: ignore[assignment]

    tok_a, uid_a = _setup_user(base_url, "veg", ["gluten"], budget=10000)
    tok_b, _ = _setup_user(base_url, "nonveg", [], budget=10000)

    with sm() as db:
        closed_dish = db.scalar(
            select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id).where(Restaurant.is_open.is_(False))
        )
        nonveg_dish = db.scalar(
            select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id).where(Restaurant.is_open.is_(True), Dish.veg_type == "nonveg")
        )
        bhel_dish = db.scalar(select(Dish).where(Dish.id.in_(POSSIBLE_UNLISTED_GLUTEN_IDS)))
        safe_veg = next(
            d
            for d in db.scalars(
                select(Dish)
                .join(Restaurant, Dish.restaurant_id == Restaurant.id)
                .where(Restaurant.is_open.is_(True), Dish.veg_type == "veg", Dish.price >= 250)
                .order_by(Dish.id.asc())
            )
            if d.allergens and "gluten" not in d.allergens
        )
        assert closed_dish and nonveg_dish and bhel_dish

    async def _run() -> None:
        async with streamablehttp_client(mcp_url, headers={"Authorization": f"Bearer {tok_a}"}) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                tools = {t.name for t in (await s.list_tools()).tools}
                # Exact 8 tools only — no high-value approval tool exposed to MCP
                assert tools == {
                    "search_restaurants",
                    "get_menu",
                    "add_to_cart",
                    "view_cart",
                    "preview_order",
                    "place_order",
                    "track_order",
                    "cancel_order",
                }

                # Guardrails: closed, diet, allergen caveat, max qty > 25
                assert (await s.call_tool("add_to_cart", {"dish_id": closed_dish.id, "quantity": 1})).isError
                assert (await s.call_tool("add_to_cart", {"dish_id": nonveg_dish.id, "quantity": 1})).isError
                assert (await s.call_tool("add_to_cart", {"dish_id": bhel_dish.id, "quantity": 1})).isError
                assert (await s.call_tool("add_to_cart", {"dish_id": safe_veg.id, "quantity": 26})).isError

                # Standard flow: add -> view -> preview -> mutate -> CART_MODIFIED -> fresh preview -> place -> track -> cancel
                add1 = await s.call_tool("add_to_cart", {"dish_id": safe_veg.id, "quantity": 1})
                assert not add1.isError
                vc = _parse(await s.call_tool("view_cart", {}))
                assert vc["items"][0]["dish_id"] == safe_veg.id

                prev1 = _parse(await s.call_tool("preview_order", {}))
                tok1 = prev1["confirmation_token"]

                # Mutate cart after preview -> CART_MODIFIED
                assert not (await s.call_tool("add_to_cart", {"dish_id": safe_veg.id, "quantity": 1})).isError
                mut_err = await s.call_tool("place_order", {"confirmation_token": tok1, "idempotency_key": "mcp-mut"})
                assert mut_err.isError

                # Expire confirmation test
                prev_exp = _parse(await s.call_tool("preview_order", {}))
                exp_tok = prev_exp["confirmation_token"]
                with sm.begin() as db:
                    row = db.scalar(select(OrderConfirmation).where(OrderConfirmation.token_hash == hash_token(exp_tok)))
                    assert row is not None
                    row.created_at = utc_now() - timedelta(minutes=10)
                    row.expires_at = utc_now() - timedelta(minutes=5)
                assert (await s.call_tool("place_order", {"confirmation_token": exp_tok, "idempotency_key": "mcp-exp"})).isError

                # Invalid confirmation token
                assert (await s.call_tool("place_order", {"confirmation_token": "invalid-token-1234567890", "idempotency_key": "mcp-bad"})).isError

                # Valid order placement + replay rejection
                prev_ok = _parse(await s.call_tool("preview_order", {}))
                ok_tok = prev_ok["confirmation_token"]
                placed = await s.call_tool("place_order", {"confirmation_token": ok_tok, "idempotency_key": "mcp-ok"})
                assert not placed.isError
                order_data = _parse(placed)
                order_id = order_data["order_id"]
                assert order_data["status"] == "PLACED"

                # Replay with different idempotency key fails
                assert (await s.call_tool("place_order", {"confirmation_token": ok_tok, "idempotency_key": "mcp-replay"})).isError

                # Track & cross-user check later
                tracked = _parse(await s.call_tool("track_order", {"order_id": order_id}))
                assert tracked["order_id"] == order_id

                # Advance to ACCEPTED (still cancellable) -> then check User B blocked
                with sm.begin() as db:
                    CommerceService(db).advance_order_status(UUID(uid_a), UUID(order_id))

                async with streamablehttp_client(mcp_url, headers={"Authorization": f"Bearer {tok_b}"}) as (rb, wb, _):
                    async with ClientSession(rb, wb) as sb:
                        await sb.initialize()
                        assert (await sb.call_tool("track_order", {"order_id": order_id})).isError
                        assert (await sb.call_tool("cancel_order", {"order_id": order_id})).isError

                # Cancel in ACCEPTED succeeds
                cancelled = _parse(await s.call_tool("cancel_order", {"order_id": order_id}))
                assert cancelled["status"] == "CANCELLED"

                # High-value order (> ₹2,000) cannot be placed via MCP without separate REST approval
                assert not (await s.call_tool("add_to_cart", {"dish_id": safe_veg.id, "quantity": 9})).isError
                hv_prev = _parse(await s.call_tool("preview_order", {}))
                assert hv_prev["requires_high_value_approval"] is True
                assert (
                    await s.call_tool(
                        "place_order",
                        {"confirmation_token": hv_prev["confirmation_token"], "idempotency_key": "mcp-hv"},
                    )
                ).isError

                # Bearer token alone MUST be rejected on /api/session/login AND approval endpoints (403)
                cid = hv_prev["confirmation_id"]
                assert (
                    httpx.post(
                        f"{base_url}/api/session/login",
                        headers={"Origin": "http://localhost:5180", "Authorization": f"Bearer {tok_a}"},
                        timeout=5.0,
                    ).status_code
                    == 403
                )
                assert (
                    httpx.get(
                        f"{base_url}/api/orders/confirmations/{cid}/review",
                        headers={"Authorization": f"Bearer {tok_a}"},
                        timeout=5.0,
                    ).status_code
                    == 403
                )

    asyncio.run(_run())
