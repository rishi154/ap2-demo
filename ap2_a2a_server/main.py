"""
UCP Gateway (formerly the standalone A2A/DIDComm server).

The DIDComm message bus and dynamic agent registry were removed: agent-to-agent
communication now uses the real A2A protocol (a2a-sdk) directly between agents, and
this service is reduced to the UCP checkout gateway the frontend still calls at
/ucp/messages/send.
"""
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ucp_handler import UCP_MESSAGE_TYPES, is_ucp_message, route_ucp_message

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="UCP Gateway",
    description="UCP checkout gateway (DIDComm bus retired; A2A handled by a2a-sdk agents)",
    version="2.0.0",
)

# CORS: explicit allowlist (wildcard + credentials is invalid per the Fetch spec).
_cors_origins = [
    o.strip()
    for o in os.getenv(
        "A2A_CORS_ORIGINS",
        "http://localhost:3000,http://localhost:5173,http://localhost:8080",
    ).split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"service": "UCP Gateway", "version": "2.0.0",
            "ucp_message_types": sorted(UCP_MESSAGE_TYPES)}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


# --------------------------------------------------------------------------- #
# UCP checkout gateway                                                         #
# --------------------------------------------------------------------------- #

class UCPMessage(BaseModel):
    """UCP-typed message routed to the payment processor / merchant."""
    id: str
    type: str
    from_did: str
    body: Dict[str, Any] = {}
    created_time: Optional[str] = None


@app.post("/ucp/messages/send")
async def send_ucp_message(message: UCPMessage):
    """Route a UCP-typed message to the merchant/processor via the UCP gateway."""
    if not is_ucp_message(message.type):
        raise HTTPException(
            status_code=400,
            detail=f"Unknown UCP message type '{message.type}'. "
                   f"Supported: {sorted(UCP_MESSAGE_TYPES)}",
        )

    msg_dict = {
        "id": message.id,
        "type": message.type,
        "from": message.from_did,
        "body": message.body,
        "created_time": message.created_time or datetime.now(timezone.utc).isoformat(),
    }
    success, result = await route_ucp_message(msg_dict)
    if not success:
        raise HTTPException(status_code=502, detail=result)
    return {"status": "routed", "message_id": message.id, "type": message.type, "result": result}


@app.get("/ucp/message-types")
async def list_ucp_message_types():
    return {"ucp_message_types": sorted(UCP_MESSAGE_TYPES)}


if __name__ == "__main__":
    logger.info("🚀 Starting UCP Gateway on port 9000 (DIDComm bus retired)")
    uvicorn.run(app, host="0.0.0.0", port=9000)
