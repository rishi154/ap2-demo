"""Runnable: serve any registered A2A agent.

    python a2a_agents_app.py                 # serve the processor (default)
    python a2a_agents_app.py fraud           # serve the fraud agent on its default port
    python a2a_agents_app.py payment_network 9202

Each agent publishes GET /.well-known/agent-card.json and POST / (A2A JSON-RPC).
"""
import sys

import uvicorn

from app.a2a_agent.base import build_app
from app.a2a_agent.registry import AGENTS


def main(argv: list[str]) -> None:
    name = argv[0] if argv else "processor"
    if name not in AGENTS:
        raise SystemExit(f"unknown agent '{name}'; choose from {sorted(AGENTS)}")
    spec, default_port = AGENTS[name]
    port = int(argv[1]) if len(argv) > 1 else default_port
    base_url = f"http://localhost:{port}"
    print(f"Serving A2A agent '{name}' ({spec.name}) at {base_url}")
    uvicorn.run(build_app(spec, base_url), host="0.0.0.0", port=port)


if __name__ == "__main__":
    main(sys.argv[1:])
