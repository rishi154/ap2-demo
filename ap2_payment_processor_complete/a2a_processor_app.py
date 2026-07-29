"""Runnable: payment-processor agent over real A2A transport.

    python a2a_processor_app.py

Serves:
    GET  /.well-known/agent-card.json   (Agent Card discovery)
    POST /                              (A2A JSON-RPC 2.0: message/send, tasks/get, ...)
"""
import os

import uvicorn

from app.a2a_agent.processor_agent import build_app

BASE_URL = os.getenv("A2A_PROCESSOR_BASE_URL", "http://localhost:9100")
app = build_app(BASE_URL)

if __name__ == "__main__":
    host = os.getenv("A2A_PROCESSOR_HOST", "0.0.0.0")
    port = int(os.getenv("A2A_PROCESSOR_PORT", "9100"))
    uvicorn.run(app, host=host, port=port)
