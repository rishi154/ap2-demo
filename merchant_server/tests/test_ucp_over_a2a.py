"""#5: the UCP shopping capabilities are served over the real A2A transport.

- dev.ucp.shopping.checkout over A2A: create a UCP session via ucp_checkout_create,
  then retrieve it via ucp_checkout_get (same agent, in-memory store).
- dev.ucp.shopping.catalog.search over A2A returns the UCP catalog shape.

Hermetic: the catalog + session core are in-memory; the agent runs in-process.
"""
import asyncio
import contextlib
import json
import threading
import time

import httpx
import pytest
import uvicorn

from a2a.client import ClientConfig, create_client
from a2a.helpers import get_message_text, new_text_message
from a2a.types import Role, SendMessageRequest, TaskState

from app.a2a_agent.base import build_app
from app.a2a_agent.registry import MERCHANT

PORT = 9146
BASE = f"http://localhost:{PORT}"


@contextlib.contextmanager
def running_merchant():
    config = uvicorn.Config(build_app(MERCHANT, BASE), host="127.0.0.1", port=PORT, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                if httpx.get(f"{BASE}/.well-known/agent-card.json", timeout=1).status_code == 200:
                    break
            except Exception:
                time.sleep(0.2)
        else:
            pytest.fail("merchant agent did not start")
        yield
    finally:
        server.should_exit = True
        thread.join(timeout=5)


async def _call(client, payload):
    msg = new_text_message(json.dumps(payload), role=Role.ROLE_USER)
    state, texts = None, []
    async for resp in client.send_message(SendMessageRequest(message=msg)):
        which = resp.WhichOneof("payload")
        if which == "task":
            state = resp.task.status.state
            if resp.task.status.message.parts:
                texts.append(get_message_text(resp.task.status.message))
        elif which == "status_update":
            state = resp.status_update.status.state
            if resp.status_update.status.message.parts:
                texts.append(get_message_text(resp.status_update.status.message))
        elif which == "message":
            texts.append(get_message_text(resp.message))
    result = next((json.loads(t) for t in texts if t and t.strip().startswith("{")), None)
    return state, result


def test_ucp_checkout_over_a2a_create_then_get():
    async def _run():
        async with httpx.AsyncClient(timeout=15) as hc:
            client = await create_client(BASE, client_config=ClientConfig(httpx_client=hc, streaming=True))
            # Create a UCP checkout session over A2A.
            state, session = await _call(client, {
                "op": "ucp_checkout_create",
                "line_items": [{"id": "prod_001", "name": "Shoes", "quantity": 2, "unit_price": 89.99}],
            })
            assert state == TaskState.TASK_STATE_COMPLETED
            assert session["id"].startswith("cs_")
            assert session["status"] in ("incomplete", "ready_for_complete")
            assert session["currency"] == "USD" and "totals" in session and "links" in session

            # Retrieve the same session over A2A.
            state2, fetched = await _call(client, {"op": "ucp_checkout_get", "session_id": session["id"]})
            assert state2 == TaskState.TASK_STATE_COMPLETED
            assert fetched["id"] == session["id"]
            return session

        return None

    with running_merchant():
        asyncio.run(_run())


def test_ucp_checkout_over_a2a_create_then_cancel():
    async def _run():
        async with httpx.AsyncClient(timeout=15) as hc:
            client = await create_client(BASE, client_config=ClientConfig(httpx_client=hc, streaming=True))
            _, session = await _call(client, {
                "op": "ucp_checkout_create",
                "line_items": [{"id": "prod_002", "name": "Headphones", "quantity": 1, "unit_price": 149.99}],
            })
            state, canceled = await _call(client, {"op": "ucp_checkout_cancel", "session_id": session["id"]})
            assert state == TaskState.TASK_STATE_COMPLETED
            assert canceled["id"] == session["id"] and canceled["status"] == "canceled"

    with running_merchant():
        asyncio.run(_run())


def test_ucp_catalog_over_a2a_returns_ucp_shape():
    async def _run():
        async with httpx.AsyncClient(timeout=15) as hc:
            client = await create_client(BASE, client_config=ClientConfig(httpx_client=hc, streaming=True))
            state, result = await _call(client, {"op": "catalog_search", "query": "shoes"})
            assert state == TaskState.TASK_STATE_COMPLETED
            # UCP catalog response shape (dev.ucp.shopping.catalog.search).
            assert "ucp" in result and "products" in result
            return result

    with running_merchant():
        asyncio.run(_run())
