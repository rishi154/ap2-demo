"""Reusable A2A agent scaffolding (a2a-sdk 1.1.2).

An AgentSpec describes one agent (identity + skills + op handlers); build_app turns
it into a FastAPI app that publishes the Agent Card at /.well-known/agent-card.json
and serves A2A JSON-RPC. RouteAgentExecutor bridges A2A tasks to the op handlers.

Message contract: a single text part containing JSON with an "op" selector, e.g.
    {"op": "<skill_id>", ...args}
The agent replies with a text part containing the JSON result and drives the Task
lifecycle submitted -> working -> completed (or failed on a handled error).

Op handlers are plain ``async def handler(payload: dict) -> dict`` and MUST lazy-import
their heavy dependencies so that building one agent never imports another's stack.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from fastapi import FastAPI, HTTPException

from a2a.helpers import get_data_parts, new_task
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import (
    add_a2a_routes_to_fastapi,
    create_agent_card_routes,
    create_jsonrpc_routes,
)
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentProvider,
    AgentSkill,
    HTTPAuthSecurityScheme,
    Part,
    SecurityScheme,
    TaskState,
)
from a2a.utils import DEFAULT_RPC_URL, TransportProtocol

logger = logging.getLogger(__name__)

OpHandler = Callable[[dict], Awaitable[dict]]
PROTOCOL_VERSION = "0.3.0"


@dataclass
class Skill:
    id: str
    name: str
    description: str
    handler: OpHandler
    tags: list[str] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)


@dataclass
class AgentSpec:
    name: str
    description: str
    skills: list[Skill]
    version: str = "0.1.0"
    organization: str = "NVRS"

    @property
    def ops(self) -> dict[str, OpHandler]:
        return {s.id: s.handler for s in self.skills}

    @property
    def default_op(self) -> str:
        return self.skills[0].id


# --------------------------------------------------------------------------- #
# Agent Card
# --------------------------------------------------------------------------- #

def build_card(spec: AgentSpec, base_url: str) -> AgentCard:
    rpc_url = base_url.rstrip("/") + DEFAULT_RPC_URL
    return AgentCard(
        name=spec.name,
        description=spec.description,
        version=spec.version,
        provider=AgentProvider(organization=spec.organization, url=base_url),
        capabilities=AgentCapabilities(streaming=True, push_notifications=False),
        default_input_modes=["text/plain", "application/json"],
        default_output_modes=["application/json"],
        supported_interfaces=[
            AgentInterface(
                url=rpc_url,
                protocol_binding=TransportProtocol.JSONRPC,
                protocol_version=PROTOCOL_VERSION,
            )
        ],
        # Always advertise the bearer security scheme; enforcement is a config toggle
        # (see build_app / A2A_REQUIRE_AUTH) — security is present, not bolted on later.
        security_schemes={
            "bearer": SecurityScheme(
                http_auth_security_scheme=HTTPAuthSecurityScheme(
                    scheme="bearer", bearer_format="opaque"
                )
            )
        },
        skills=[
            AgentSkill(
                id=s.id,
                name=s.name,
                description=s.description,
                tags=s.tags,
                examples=s.examples,
            )
            for s in spec.skills
        ],
    )


# --------------------------------------------------------------------------- #
# Agent Executor
# --------------------------------------------------------------------------- #

class RouteAgentExecutor(AgentExecutor):
    """Dispatches A2A messages to an AgentSpec's op handlers."""

    def __init__(self, spec: AgentSpec):
        self._ops = spec.ops
        self._default_op = spec.default_op

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        # A new task must be enqueued before any TaskStatusUpdate is emitted.
        if context.current_task is None:
            await event_queue.enqueue_event(
                new_task(
                    context.task_id,
                    context.context_id,
                    TaskState.TASK_STATE_SUBMITTED,
                )
            )
        await updater.start_work()

        raw = (context.get_user_input() or "").strip()
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError as exc:
            await self._fail(updater, {"error": f"invalid JSON input: {exc}"})
            return
        payload = parsed if isinstance(parsed, dict) else {}

        # Merge structured A2A DataParts (e.g. AP2 mandates keyed by ap2.mandates.*).
        message = getattr(context, "message", None)
        if message is not None:
            for data in get_data_parts(message.parts):
                if isinstance(data, dict):
                    payload.update(data)

        op = payload.pop("op", self._default_op)
        handler = self._ops.get(op)
        if handler is None:
            await self._fail(
                updater,
                {"error": f"unknown op '{op}'", "available_ops": sorted(self._ops)},
            )
            return

        try:
            result = await handler(payload)
        except HTTPException as exc:
            await self._fail(
                updater,
                {"error": exc.detail, "status_code": exc.status_code, "op": op},
            )
            return
        except Exception as exc:  # noqa: BLE001 — surface as task failure
            logger.exception("A2A executor op '%s' failed", op)
            await self._fail(updater, {"error": str(exc), "op": op})
            return

        await updater.complete(
            updater.new_agent_message([Part(text=json.dumps(result))])
        )

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        await self._fail(updater, {"error": "cancellation is not supported"})

    @staticmethod
    async def _fail(updater: TaskUpdater, body: dict) -> None:
        await updater.failed(updater.new_agent_message([Part(text=json.dumps(body))]))


# --------------------------------------------------------------------------- #
# App assembly
# --------------------------------------------------------------------------- #

def _resolve_auth(require_auth, bearer_tokens):
    """Resolve auth config from explicit args or the environment."""
    import os

    if require_auth is None:
        require_auth = os.getenv("A2A_REQUIRE_AUTH", "false").lower() == "true"
    if bearer_tokens is None:
        bearer_tokens = {
            t.strip() for t in os.getenv("A2A_BEARER_TOKENS", "").split(",") if t.strip()
        }
    else:
        bearer_tokens = set(bearer_tokens)
    return require_auth, bearer_tokens


def sqlite_task_store(db_path: str):
    """Build a durable A2A task store backed by SQLite (aiosqlite).

    Tasks then survive restarts and are shared across workers — call
    ``await store.initialize()`` once (build_app wires this on startup).
    Imports are local so base.py stays importable without SQLAlchemy installed.
    """
    from sqlalchemy.ext.asyncio import create_async_engine

    from a2a.server.tasks import DatabaseTaskStore

    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    return DatabaseTaskStore(engine, create_table=True)


def build_app(
    spec: AgentSpec, base_url: str, require_auth=None, bearer_tokens=None, task_store=None
) -> FastAPI:
    """Build a FastAPI app serving one agent over A2A.

    Bearer auth on the JSON-RPC endpoint is a config toggle (A2A_REQUIRE_AUTH /
    A2A_BEARER_TOKENS, or explicit args). Agent Card discovery (GET) is always open.
    Task storage defaults to in-memory; set A2A_TASK_DB (or pass task_store) for a
    durable SQLite-backed store.
    """
    import os

    from fastapi.responses import JSONResponse

    card = build_card(spec, base_url)
    if task_store is None:
        db = os.getenv("A2A_TASK_DB")
        task_store = sqlite_task_store(db) if db else InMemoryTaskStore()
    handler = DefaultRequestHandler(
        agent_executor=RouteAgentExecutor(spec),
        task_store=task_store,
        agent_card=card,
    )
    app = FastAPI(title=f"{spec.name} — A2A")

    if hasattr(task_store, "initialize"):
        @app.on_event("startup")
        async def _init_task_store():
            await task_store.initialize()

    require_auth, bearer_tokens = _resolve_auth(require_auth, bearer_tokens)
    if require_auth:
        @app.middleware("http")
        async def _bearer_auth(request, call_next):
            # Discovery (GET, incl. the Agent Card) stays open; RPC calls need a token.
            if request.method == "GET":
                return await call_next(request)
            auth = request.headers.get("authorization", "")
            token = auth[7:] if auth.lower().startswith("bearer ") else None
            if not token or token not in bearer_tokens:
                return JSONResponse(
                    {"error": "unauthorized: valid Bearer token required"}, status_code=401
                )
            return await call_next(request)

    add_a2a_routes_to_fastapi(
        app,
        agent_card_routes=create_agent_card_routes(card),
        # Card advertises protocol_version 0.3.0 → register the v0.3 method names.
        jsonrpc_routes=create_jsonrpc_routes(
            handler, rpc_url=DEFAULT_RPC_URL, enable_v0_3_compat=True
        ),
    )
    return app
