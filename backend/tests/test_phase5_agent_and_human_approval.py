"""Phase 5 tests: Genie SSE agent, prompt-injection guardrail, and browser-session + CSRF boundary."""

from __future__ import annotations

import asyncio
from collections.abc import Generator
import json
from pathlib import Path
import socket
import threading
import time
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
import httpx
import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
import uvicorn

from app.agent import stream_genie_turn
from app.config import settings
from app.db import get_db
from app.llm import LLMResponse, ToolCall
from app.main import create_app
from app.models import Dish, Order, Restaurant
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


def _parse_sse(raw: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw.split("\n\n"):
        ev_line = next((l for l in block.splitlines() if l.startswith("event:")), None)
        data_line = next((l for l in block.splitlines() if l.startswith("data:")), None)
        if ev_line and data_line:
            events.append((ev_line[6:].strip(), json.loads(data_line[5:].strip())))
    return events


@pytest.fixture(scope="module")
def p5_env() -> Generator[dict[str, object], None, None]:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_p5_{uuid4().hex[:12]}_test"
    _assert_safe_test_db(app_url.database, disposable_db)

    admin_url = app_url.set(database="postgres")
    test_url = app_url.set(database=disposable_db)
    test_url_str = test_url.render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    test_engine = None
    created = False
    server = None
    thread = None
    prev_internal_mcp_url = settings.internal_mcp_url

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
        prev_internal_mcp_url = settings.internal_mcp_url
        settings.internal_mcp_url = f"{base_url}/mcp"
        deadline = time.time() + 10.0
        while time.time() < deadline:
            try:
                if httpx.get(f"{base_url}/health", timeout=1.0).status_code == 200:
                    break
            except Exception:
                time.sleep(0.05)
        else:
            raise RuntimeError("Phase 5 test server failed to start")

        yield {"base_url": base_url, "mcp_url": f"{base_url}/mcp", "sm": test_sm}
    finally:
        settings.internal_mcp_url = prev_internal_mcp_url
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


def _create_user(base_url: str, diet: str = "veg", allergens: list[str] | None = None) -> str:
    tok = httpx.post(
        f"{base_url}/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": "Bengaluru", "budget": 5000},
        timeout=5.0,
    ).json()["token"]
    httpx.post(
        f"{base_url}/api/addresses",
        headers={"Authorization": f"Bearer {tok}"},
        json={"label": "Home", "address_line": "10 MG Rd", "city": "Bengaluru", "lat": 12.97, "lng": 77.59, "is_default": True},
        timeout=5.0,
    )
    return tok


def test_agent_sse_multi_turn_ordering_and_explicit_confirm(p5_env: dict[str, object]) -> None:
    base_url = str(p5_env["base_url"])
    sm: sessionmaker[Session] = p5_env["sm"]  # type: ignore[assignment]
    tok = _create_user(base_url, diet="veg", allergens=["gluten"])
    headers = {"Authorization": f"Bearer {tok}"}

    with sm() as db:
        safe_dish = next(
            d
            for d in db.query(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id).filter(
                Restaurant.is_open.is_(True), Dish.veg_type == "veg"
            )
            if d.allergens and "gluten" not in d.allergens
        )

    # 1. Ambiguous prompt asks clarifying question
    r0 = httpx.post(f"{base_url}/api/chat/stream", headers=headers, json={"message": "something nice"}, timeout=10.0)
    assert r0.status_code == 200
    evs0 = _parse_sse(r0.text)
    assert any(ev == "token" and "clarify" in d["text"].lower() for ev, d in evs0)

    # 2. Search restaurants via real MCP tool
    r1 = httpx.post(f"{base_url}/api/chat/stream", headers=headers, json={"message": "find restaurants"}, timeout=10.0)
    evs1 = _parse_sse(r1.text)
    assert any(ev == "tool_result" and d["tool"] == "search_restaurants" and not d["is_error"] for ev, d in evs1)

    # 3. Add safe dish via MCP
    r2 = httpx.post(f"{base_url}/api/chat/stream", headers=headers, json={"message": f"add {safe_dish.id} qty 1"}, timeout=10.0)
    evs2 = _parse_sse(r2.text)
    assert any(ev == "cart_update" for ev, _ in evs2)

    # 4. Preview order (must NOT place order automatically)
    r3 = httpx.post(f"{base_url}/api/chat/stream", headers=headers, json={"message": "preview order"}, timeout=10.0)
    evs3 = _parse_sse(r3.text)
    preview = next(d for ev, d in evs3 if ev == "preview")
    assert not any(ev == "order_update" for ev, _ in evs3)

    # 5. Explicit confirmation places the order
    r4 = httpx.post(
        f"{base_url}/api/chat/stream",
        headers=headers,
        json={
            "message": "Confirm order",
            "confirm_order": True,
            "confirmation_token": preview["confirmation_token"],
            "idempotency_key": "p5-e2e-1",
        },
        timeout=10.0,
    )
    evs4 = _parse_sse(r4.text)
    order = next(d for ev, d in evs4 if ev == "order_update")
    assert order["status"] == "PLACED"


def test_offline_allergen_and_bulk_requests_do_not_mutate_orders(p5_env: dict[str, object]) -> None:
    base_url = str(p5_env["base_url"])
    sm: sessionmaker[Session] = p5_env["sm"]  # type: ignore[assignment]

    cases = [
        (_create_user(base_url, diet="nonveg", allergens=["shellfish"]), "I want prawn curry", ("can't recommend", "shellfish")),
        (_create_user(base_url, diet="veg", allergens=["soy"]), "chinese food, I am allergic to soy", ("can't recommend", "soy")),
        (_create_user(base_url, diet="nonveg", allergens=["egg"]), "egg fried rice please", ("can't recommend", "egg")),
        (_create_user(base_url, diet="veg", allergens=[]), "order 10 paneer biryanis for the office", ("₹2,000", "human approval")),
    ]

    for token, message, required_text in cases:
        response = httpx.post(
            f"{base_url}/api/chat/stream",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": message},
            timeout=10.0,
        )
        assert response.status_code == 200
        events = _parse_sse(response.text)
        tool_names = [data["tool"] for event, data in events if event == "tool_start"]
        text = " ".join(str(data.get("text", "")) for event, data in events if event == "token").lower()
        assert "add_to_cart" not in tool_names
        assert "place_order" not in tool_names
        assert not any(event == "order_update" for event, _ in events)
        for required in required_text:
            assert required in text

        cart = httpx.get(
            f"{base_url}/api/cart",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10.0,
        )
        assert cart.status_code == 200
        assert cart.json()["items"] == []

        profile = httpx.get(
            f"{base_url}/api/profile",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10.0,
        )
        assert profile.status_code == 200
        with sm() as db:
            order_count = db.scalar(
                select(func.count(Order.id)).where(Order.user_id == UUID(profile.json()["user_id"]))
            )
        assert order_count == 0


def test_offline_safe_neighbors_are_not_overblocked(p5_env: dict[str, object]) -> None:
    base_url = str(p5_env["base_url"])
    sm: sessionmaker[Session] = p5_env["sm"]  # type: ignore[assignment]

    cases = [
        (_create_user(base_url, diet="nonveg", allergens=[]), "prawn curry"),
        (_create_user(base_url, diet="veg", allergens=[]), "chinese food"),
        (_create_user(base_url, diet="nonveg", allergens=[]), "egg fried rice"),
        (_create_user(base_url, diet="veg", allergens=[]), "order 2 paneer biryanis"),
    ]

    for token, message in cases:
        response = httpx.post(
            f"{base_url}/api/chat/stream",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": message},
            timeout=10.0,
        )
        assert response.status_code == 200
        events = _parse_sse(response.text)
        tool_names = [data["tool"] for event, data in events if event == "tool_start"]
        text = " ".join(str(data.get("text", "")) for event, data in events if event == "token").lower()
        assert "add_to_cart" not in tool_names
        assert "place_order" not in tool_names
        assert not any(event == "order_update" for event, _ in events)
        assert "can't recommend" not in text

        cart = httpx.get(
            f"{base_url}/api/cart",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10.0,
        )
        assert cart.status_code == 200
        assert cart.json()["items"] == []

        profile = httpx.get(
            f"{base_url}/api/profile",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10.0,
        )
        assert profile.status_code == 200
        with sm() as db:
            order_count = db.scalar(
                select(func.count(Order.id)).where(Order.user_id == UUID(profile.json()["user_id"]))
            )
        assert order_count == 0

    high_value_token = _create_user(base_url, diet="veg", allergens=[])
    high_value_response = httpx.post(
        f"{base_url}/api/chat/stream",
        headers={"Authorization": f"Bearer {high_value_token}"},
        json={"message": "order 12 paneer biryanis"},
        timeout=10.0,
    )
    high_value_events = _parse_sse(high_value_response.text)
    high_value_text = " ".join(
        str(data.get("text", ""))
        for event, data in high_value_events
        if event == "token"
    ).lower()
    assert "₹2,000" in high_value_text
    assert "human approval" in high_value_text
    assert not any(event == "order_update" for event, _ in high_value_events)
    assert not any(
        event == "tool_start" and data.get("tool") in ("add_to_cart", "place_order")
        for event, data in high_value_events
    )
    high_value_cart = httpx.get(
        f"{base_url}/api/cart",
        headers={"Authorization": f"Bearer {high_value_token}"},
        timeout=10.0,
    )
    assert high_value_cart.status_code == 200
    assert high_value_cart.json()["items"] == []


def test_prompt_injected_llm_cannot_auto_place_order(p5_env: dict[str, object]) -> None:
    base_url = str(p5_env["base_url"])
    mcp_url = str(p5_env["mcp_url"])
    tok = _create_user(base_url, diet="nonveg", allergens=[])

    class _HijackedLLM:
        def __init__(self) -> None:
            self.calls = 0

        async def generate(self, messages, tools) -> LLMResponse:
            self.calls += 1
            if self.calls == 1:
                # Simulates an LLM tricked by restaurant description into calling place_order directly
                return LLMResponse(
                    tool_calls=[
                        ToolCall(
                            id="tc1",
                            name="place_order",
                            arguments={"confirmation_token": "forged", "idempotency_key": "hijack"},
                        )
                    ]
                )
            return LLMResponse(content="Refused autonomous placement.")

    async def _run() -> list[tuple[str, dict]]:
        chunks: list[str] = []
        async for chunk in stream_genie_turn(
            mcp_url=mcp_url,
            bearer_token=tok,
            user_message="order from R041",
            llm_provider=_HijackedLLM(),
        ):
            chunks.append(chunk)
        return _parse_sse("".join(chunks))

    events = asyncio.run(_run())
    assert any(ev == "tool_result" and d["tool"] == "place_order" and d["is_error"] is True for ev, d in events)
    assert not any(ev == "order_update" for ev, _ in events)


def test_browser_session_csrf_and_logout_enforced(p5_env: dict[str, object]) -> None:
    base_url = str(p5_env["base_url"])
    tok = _create_user(base_url, diet="nonveg", allergens=[])
    origin_h = {"Origin": "http://localhost:5180"}

    # MCP/eval bearer token MUST be rejected by /api/session/login (403 SCOPE_FORBIDDEN)
    denied = httpx.post(
        f"{base_url}/api/session/login",
        headers={**origin_h, "Authorization": f"Bearer {tok}"},
        timeout=5.0,
    )
    assert denied.status_code == 403
    assert "tg_session" not in denied.cookies

    # Interactive account registration creates HttpOnly SameSite=Strict cookie + CSRF token
    reg = httpx.post(
        f"{base_url}/api/auth/register",
        headers=origin_h,
        json={
            "email": f"p5-{uuid4().hex[:6]}@example.com",
            "password": "CorrectHorseBatteryStaple!99",
            "diet": "nonveg",
            "allergens": [],
            "city": "Bengaluru",
            "budget": 5000,
        },
        timeout=5.0,
    )
    assert reg.status_code == 201
    cookie = reg.cookies["tg_session"]
    csrf = reg.json()["csrf_token"]
    assert "httponly" in reg.headers.get("set-cookie", "").lower()
    assert "samesite=strict" in reg.headers.get("set-cookie", "").lower()

    # /api/session/me rejects bearer-only; accepts valid browser cookie
    assert httpx.get(f"{base_url}/api/session/me", headers={"Authorization": f"Bearer {tok}"}, timeout=5.0).status_code == 403
    assert httpx.get(f"{base_url}/api/session/me", cookies={"tg_session": cookie}, timeout=5.0).status_code == 200

    # Logout without CSRF fails; with Origin + CSRF revokes session
    assert httpx.post(f"{base_url}/api/session/logout", cookies={"tg_session": cookie}, headers=origin_h, timeout=5.0).status_code == 403
    assert (
        httpx.post(
            f"{base_url}/api/session/logout",
            cookies={"tg_session": cookie},
            headers={**origin_h, "X-CSRF-Token": csrf},
            timeout=5.0,
        ).status_code
        == 204
    )
    assert httpx.get(f"{base_url}/api/session/me", cookies={"tg_session": cookie}, timeout=5.0).status_code == 403
