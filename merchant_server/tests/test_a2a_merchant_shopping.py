"""Phase 1 (merchant + shopping) A2A tests.

Proves the merchant agent serves its catalog over real A2A, and that the shopping
agent orchestrates by calling the merchant agent over A2A (agent-to-agent). Hermetic:
the catalog is in-memory, both agents run in in-process uvicorn threads.
"""
import asyncio
import contextlib
import json
import os
import threading
import time

import httpx
import pytest
import uvicorn

from a2a.client import ClientConfig, create_client
from a2a.helpers import get_message_text, new_text_message
from a2a.types import Role, SendMessageRequest, TaskState

from app.a2a_agent.base import build_app
from app.a2a_agent.registry import AGENTS, MERCHANT, SHOPPING

MERCHANT_PORT = 9110
SHOPPING_PORT = 9111


@contextlib.contextmanager
def running_agent(spec, port):
    base_url = f"http://localhost:{port}"
    config = uvicorn.Config(build_app(spec, base_url), host="127.0.0.1",
                            port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    card_url = f"{base_url}/.well-known/agent-card.json"
    try:
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                if httpx.get(card_url, timeout=1).status_code == 200:
                    break
            except Exception:
                time.sleep(0.2)
        else:
            pytest.fail(f"A2A agent '{spec.name}' did not start in time")
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5)


async def _send(base_url: str, payload: dict):
    async with httpx.AsyncClient(timeout=15) as httpx_client:
        client = await create_client(
            base_url,
            client_config=ClientConfig(httpx_client=httpx_client, streaming=True),
        )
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
        return state, texts


def _first_result(texts, key):
    return next((json.loads(t) for t in texts if t and key in t), None)


# --------------------------------------------------------------------------- #

def test_merchant_and_shopping_cards_discoverable():
    for name, (spec, port) in AGENTS.items():
        with running_agent(spec, port + 40) as base_url:
            card = httpx.get(f"{base_url}/.well-known/agent-card.json", timeout=5).json()
            assert card["name"] == spec.name, name
            assert {s.id for s in spec.skills} <= {s["id"] for s in card["skills"]}


def test_merchant_catalog_search_roundtrip():
    with running_agent(MERCHANT, MERCHANT_PORT):
        state, texts = asyncio.run(
            _send(f"http://localhost:{MERCHANT_PORT}", {"op": "catalog_search"})
        )
    assert state == TaskState.TASK_STATE_COMPLETED
    result = _first_result(texts, "products")
    assert result is not None, f"no catalog result: {texts}"
    assert len(result["products"]) > 0


def test_shopping_agent_calls_merchant_over_a2a():
    """The crown jewel: shopping -> (A2A) -> merchant catalog, end to end."""
    os.environ["MERCHANT_A2A_URL"] = f"http://localhost:{MERCHANT_PORT}"
    with running_agent(MERCHANT, MERCHANT_PORT), running_agent(SHOPPING, SHOPPING_PORT):
        state, texts = asyncio.run(
            _send(f"http://localhost:{SHOPPING_PORT}", {"op": "find_products"})
        )
    assert state == TaskState.TASK_STATE_COMPLETED
    result = _first_result(texts, "via")
    assert result is not None, f"no shopping result: {texts}"
    assert result["via"] == "a2a:merchant.catalog_search"
    assert result["count"] > 0
    assert result["products"][0]["id"]
