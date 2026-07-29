"""Phase 4 (follow-up): A2A tasks are durable when the agent uses a SQLite-backed
DatabaseTaskStore. Proves the task row is written to the DB (survives restart /
is shared across workers), sidestepping owner-scoping by reading the DB directly.
"""
import asyncio
import contextlib
import json
import sqlite3
import threading
import time

import httpx
import pytest
import uvicorn

from a2a.client import ClientConfig, create_client
from a2a.helpers import get_message_text, new_text_message
from a2a.types import Role, SendMessageRequest, TaskState

from app.a2a_agent.base import build_app, sqlite_task_store
from app.a2a_agent.registry import FRAUD


@contextlib.contextmanager
def running_agent(spec, port, task_store):
    base_url = f"http://localhost:{port}"
    config = uvicorn.Config(build_app(spec, base_url, task_store=task_store),
                            host="127.0.0.1", port=port, log_level="warning")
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


async def _score(base_url):
    async with httpx.AsyncClient(timeout=15) as httpx_client:
        client = await create_client(
            base_url, client_config=ClientConfig(httpx_client=httpx_client, streaming=True)
        )
        msg = new_text_message(json.dumps({"op": "score", "user_id": "u1", "amount": 42.0}),
                               role=Role.ROLE_USER)
        state, texts = None, []
        async for resp in client.send_message(SendMessageRequest(message=msg)):
            which = resp.WhichOneof("payload")
            if which == "task":
                state = resp.task.status.state
            elif which == "status_update":
                state = resp.status_update.status.state
                if resp.status_update.status.message.parts:
                    texts.append(get_message_text(resp.status_update.status.message))
            elif which == "message":
                texts.append(get_message_text(resp.message))
        return state, texts


def test_task_is_persisted_to_sqlite(tmp_path):
    db = str(tmp_path / "tasks.db")
    store = sqlite_task_store(db)
    with running_agent(FRAUD, 9145, task_store=store) as base_url:
        state, texts = asyncio.run(_score(base_url))
    assert state == TaskState.TASK_STATE_COMPLETED

    # The task row is durably in the DB (independent of the running server / owner scope).
    conn = sqlite3.connect(db)
    try:
        rows = conn.execute("SELECT id FROM tasks").fetchall()
    finally:
        conn.close()
    assert len(rows) >= 1, "expected at least one persisted task row"
