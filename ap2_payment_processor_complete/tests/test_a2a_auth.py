"""Phase 4: bearer auth on the A2A agents (declare on the card + enforce, toggled).

Enforcement is exercised hermetically with TestClient; a live authenticated round-trip
proves a real a2a-sdk client can call a protected agent by presenting the token.
"""
import asyncio
import contextlib
import json
import threading
import time

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from a2a.client import ClientConfig, create_client
from a2a.helpers import get_message_text, new_text_message
from a2a.types import Role, SendMessageRequest, TaskState

from app.a2a_agent.base import build_app
from app.a2a_agent.registry import FRAUD, PROCESSOR

_RPC_BODY = {"jsonrpc": "2.0", "id": "1", "method": "message/send", "params": {}}


# --------------------------------------------------------------------------- #
# Declare + enforce (hermetic)
# --------------------------------------------------------------------------- #

def test_card_advertises_bearer_scheme():
    client = TestClient(build_app(PROCESSOR, "http://localhost:9100"))
    card = client.get("/.well-known/agent-card.json").json()
    # proto->JSON renders the field camelCase per the A2A wire format.
    schemes = card["securitySchemes"]
    assert schemes["bearer"]["httpAuthSecurityScheme"]["scheme"] == "bearer"


def test_rpc_requires_bearer_when_enabled():
    app = build_app(PROCESSOR, "http://localhost:9100",
                    require_auth=True, bearer_tokens={"secret123"})
    client = TestClient(app)
    # Discovery stays open.
    assert client.get("/.well-known/agent-card.json").status_code == 200
    # RPC needs a valid token.
    assert client.post("/", json=_RPC_BODY).status_code == 401
    assert client.post("/", json=_RPC_BODY, headers={"Authorization": "Bearer nope"}).status_code == 401
    ok = client.post("/", json=_RPC_BODY, headers={"Authorization": "Bearer secret123"})
    assert ok.status_code != 401  # reached the handler (auth passed)


def test_auth_is_off_by_default():
    client = TestClient(build_app(PROCESSOR, "http://localhost:9100"))
    assert client.post("/", json=_RPC_BODY).status_code != 401


# --------------------------------------------------------------------------- #
# Live authenticated round-trip with a real a2a-sdk client
# --------------------------------------------------------------------------- #

@contextlib.contextmanager
def running_agent(spec, port, **auth):
    base_url = f"http://localhost:{port}"
    config = uvicorn.Config(build_app(spec, base_url, **auth), host="127.0.0.1",
                            port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                if httpx.get(f"{base_url}/.well-known/agent-card.json", timeout=1).status_code == 200:
                    break
            except Exception:
                time.sleep(0.2)
        else:
            pytest.fail("agent did not start")
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def _score(headers):
    async def _run():
        async with httpx.AsyncClient(timeout=15, headers=headers) as httpx_client:
            client = await create_client(
                "http://localhost:9144",
                client_config=ClientConfig(httpx_client=httpx_client, streaming=True),
            )
            msg = new_text_message(
                json.dumps({"op": "score", "user_id": "u1", "amount": 42.0}), role=Role.ROLE_USER
            )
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
    return asyncio.run(_run())


def test_authenticated_client_roundtrip():
    """A real a2a client presenting the bearer token completes a task on a protected agent."""
    with running_agent(FRAUD, 9144, require_auth=True, bearer_tokens={"tok-abc"}):
        state, texts = _score({"Authorization": "Bearer tok-abc"})
    assert state == TaskState.TASK_STATE_COMPLETED
    assert any(t and "fraud_score" in t for t in texts)
