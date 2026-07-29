"""Phase 1 A2A transport tests.

External a2a-sdk clients transact with the processor stack over real A2A (Agent Card
discovery + JSON-RPC message/send + Task lifecycle), wrapping existing route logic.

Hermetic: apps run in in-process uvicorn threads; the fraud_preview / fraud-score ops
are pure computation (no DB, no payment network), so Tasks reach COMPLETED.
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
from app.a2a_agent.registry import AGENTS, FRAUD, PROCESSOR


@contextlib.contextmanager
def running_agent(spec, port):
    """Serve one AgentSpec in a background uvicorn thread; yield its base URL."""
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
    """Send one A2A message; return (terminal_state, [result_texts])."""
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

def test_all_registered_agent_cards_are_discoverable():
    """Every agent in the registry publishes a spec-compliant Agent Card."""
    for name, (spec, port) in AGENTS.items():
        with running_agent(spec, port + 40) as base_url:
            card = httpx.get(f"{base_url}/.well-known/agent-card.json", timeout=5).json()
            assert card["name"] == spec.name, name
            assert {s.id for s in spec.skills} <= {s["id"] for s in card["skills"]}


def test_processor_fraud_preview_roundtrip():
    with running_agent(PROCESSOR, 9137):
        state, texts = asyncio.run(
            _send("http://localhost:9137",
                  {"op": "fraud_preview", "user_id": "u1", "amount": 42.0})
        )
    assert state == TaskState.TASK_STATE_COMPLETED
    result = _first_result(texts, "fraud_score_without_ap2")
    assert result is not None, f"no fraud result: {texts}"
    assert result["reduction"] >= 0


def test_fraud_agent_score_roundtrip():
    with running_agent(FRAUD, 9138):
        state, texts = asyncio.run(
            _send("http://localhost:9138",
                  {"op": "score", "user_id": "u1", "amount": 42.0, "mandate_valid": True})
        )
    assert state == TaskState.TASK_STATE_COMPLETED
    result = _first_result(texts, "fraud_score")
    assert result is not None, f"no score result: {texts}"
    assert 0.0 <= result["fraud_score"] <= 1.0
    assert isinstance(result["would_decline"], bool)
