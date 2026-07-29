"""Payment-processor A2A agent — thin shim over the reusable base + registry.

Kept for backward-compatible imports (a2a_processor_app.py, existing tests).
The agent definition now lives in registry.PROCESSOR and the scaffolding in base.py.
"""
from fastapi import FastAPI

from a2a.types import AgentCard

from .base import build_app as _build_app, build_card
from .registry import PROCESSOR

DEFAULT_BASE_URL = "http://localhost:9100"


def build_agent_card(base_url: str = DEFAULT_BASE_URL) -> AgentCard:
    return build_card(PROCESSOR, base_url)


def build_app(base_url: str = DEFAULT_BASE_URL) -> FastAPI:
    return _build_app(PROCESSOR, base_url)
