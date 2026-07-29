"""
Standalone A2A Server - Agent Registry and Message Router
Agents can register dynamically and communicate via A2A messages
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Optional, List, Any
import uvicorn
import logging
import httpx
from datetime import datetime, timezone
from ucp_handler import is_ucp_message, route_ucp_message, UCP_MESSAGE_TYPES

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AP2 A2A Server",
    description="Standalone Agent-to-Agent Communication Server",
    version="1.0.0"
)

import os

# CORS: wildcard origin with credentials is invalid per the Fetch spec and unsafe.
# Read an explicit allowlist from A2A_CORS_ORIGINS (comma-separated); default to
# common local dev origins. Only enable credentials when origins are explicit.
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

# In-memory agent registry
agent_registry: Dict[str, dict] = {}
message_log: List[dict] = []

class AgentRegistration(BaseModel):
    agent_id: str
    agent_type: str
    endpoint: str
    did: str
    public_key: str
    capabilities: Optional[List[str]] = []
    ucp_capabilities: Optional[List[str]] = []
    ucp_profile_url: Optional[str] = None

class A2AMessage(BaseModel):
    # DIDComm message format
    id: str
    type: str
    from_field: str = None  # 'from' is reserved keyword
    to: str
    created_time: str
    body: dict
    jws: str  # JWS signature
    
    class Config:
        fields = {'from_field': 'from'}

@app.get("/")
async def root():
    return {
        "service": "AP2 A2A Server",
        "version": "1.0.0",
        "agents_registered": len(agent_registry),
        "messages_routed": len(message_log)
    }

@app.post("/agents/register")
async def register_agent(registration: AgentRegistration):
    """Register a new agent"""
    
    if registration.agent_id in agent_registry:
        raise HTTPException(400, f"Agent {registration.agent_id} already registered")
    
    agent_registry[registration.agent_id] = {
        "agent_id": registration.agent_id,
        "agent_type": registration.agent_type,
        "endpoint": registration.endpoint,
        "did": registration.did,
        "public_key": registration.public_key,
        "capabilities": registration.capabilities,
        "ucp_capabilities": registration.ucp_capabilities,
        "ucp_profile_url": registration.ucp_profile_url,
        "registered_at": datetime.now(timezone.utc).isoformat(),
        "status": "active"
    }
    
    logger.info(f"✓ Agent registered: {registration.agent_id} ({registration.agent_type}) at {registration.endpoint}")
    
    return {
        "status": "registered",
        "agent_id": registration.agent_id,
        "message": f"Agent {registration.agent_id} registered successfully"
    }

@app.get("/agents")
async def list_agents():
    """List all registered agents"""
    return {
        "agents": list(agent_registry.values()),
        "count": len(agent_registry)
    }

@app.get("/agents/{agent_id}")
async def get_agent(agent_id: str):
    """Get agent details"""
    if agent_id not in agent_registry:
        raise HTTPException(404, f"Agent {agent_id} not found")
    return agent_registry[agent_id]

@app.delete("/agents/{agent_id}")
async def unregister_agent(agent_id: str):
    """Unregister an agent"""
    if agent_id not in agent_registry:
        raise HTTPException(404, f"Agent {agent_id} not found")
    
    agent = agent_registry.pop(agent_id)
    logger.info(f"✗ Agent unregistered: {agent_id}")
    
    return {
        "status": "unregistered",
        "agent_id": agent_id
    }

@app.post("/messages/send")
async def send_message(message: dict):
    """Route DIDComm message to target agent with signature verification"""
    
    # Extract DIDs from DIDComm message
    from_did = message.get("from")
    to_did = message.get("to")
    message_type = message.get("type")
    jws_signature = message.get("jws")
    
    if not all([from_did, to_did, message_type, jws_signature]):
        raise HTTPException(400, "Invalid DIDComm message format")
    
    # Find sender agent for verification
    sender_agent = None
    for agent in agent_registry.values():
        if agent["did"] == from_did:
            sender_agent = agent
            break
    
    if not sender_agent:
        raise HTTPException(404, f"Sender agent with DID {from_did} not found")
    
    # Verify DIDComm signature
    try:
        # Import verification utilities
        import sys
        import os
        sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'ap2_payment_processor_complete')))
        
        from app.didcomm_messaging import DIDCommMessage
        from app.crypto_utils import KeyManager
        
        sender_public_key = KeyManager.load_public_key(sender_agent["public_key"])
        is_valid = DIDCommMessage.verify(message, sender_public_key)
        
        if not is_valid:
            logger.warning(f"✗ Invalid DIDComm signature from {from_did[:20]}...")
            raise HTTPException(401, "Invalid message signature")
        
        logger.info(f"✓ DIDComm signature verified for {from_did[:20]}...")
        
    except ImportError as e:
        # Fail closed: if the verification module is unavailable we must NOT route
        # an unverified DIDComm message. Previously this path silently continued.
        logger.error(f"✗ Signature verification unavailable (import error): {e}")
        raise HTTPException(
            503,
            "Signature verification unavailable; refusing to route unverified message",
        )
    except HTTPException:
        # Preserve the explicit 401 raised above on an invalid signature.
        raise
    except Exception as e:
        logger.error(f"✗ Signature verification failed: {e}")
        raise HTTPException(401, f"Signature verification failed: {str(e)}")
    
    # Find target agent by DID
    target_agent = None
    for agent in agent_registry.values():
        if agent["did"] == to_did:
            target_agent = agent
            break
    
    if not target_agent:
        raise HTTPException(404, f"Target agent with DID {to_did} not found")
    
    # Log message
    message_log.append({
        "from": from_did,
        "to": to_did,
        "type": message_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "verified": True
    })
    
    logger.info(f"📨 Routing DIDComm message: {from_did[:20]}... → {to_did[:20]}... ({message_type})")
    
    # Forward message to target agent
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                target_agent["endpoint"],
                json=message  # Forward DIDComm message as-is
            )
            result = response.json()
        
        logger.info(f"✓ Message delivered to {target_agent['agent_id']}")
        
        return {
            "status": "delivered",
            "target_agent": target_agent["agent_id"],
            "response": result
        }
    
    except Exception as e:
        logger.error(f"✗ Message delivery failed: {str(e)}")
        raise HTTPException(500, f"Failed to deliver message: {str(e)}")

@app.get("/messages/log")
async def get_message_log():
    """Get message routing log"""
    return {
        "messages": message_log,
        "count": len(message_log)
    }

@app.post("/agents/discover")
async def discover_agents(
    agent_type: Optional[str] = None,
    capability: Optional[str] = None,
    ucp_capability: Optional[str] = None
):
    """Discover agents by type, capability, or UCP capability"""

    results = list(agent_registry.values())

    if agent_type:
        results = [a for a in results if a["agent_type"] == agent_type]

    if capability:
        results = [a for a in results if capability in a.get("capabilities", [])]

    if ucp_capability:
        results = [a for a in results if ucp_capability in a.get("ucp_capabilities", [])]

    return {
        "agents": results,
        "count": len(results)
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "agents_online": len([a for a in agent_registry.values() if a["status"] == "active"]),
        "total_agents": len(agent_registry),
        "messages_routed": len(message_log)
    }


# --------------------------------------------------------------------------- #
# UCP A2A Binding                                                              #
# --------------------------------------------------------------------------- #

class UCPMessage(BaseModel):
    """UCP-typed A2A message"""
    id: str
    type: str
    from_did: str
    body: Dict[str, Any] = {}
    created_time: Optional[str] = None


@app.post("/ucp/messages/send")
async def send_ucp_message(message: UCPMessage):
    """Route a UCP-typed message to the payment processor.

    Unlike DIDComm routing (which forwards to a registered agent endpoint),
    UCP messages are handled directly by this server's UCP gateway,
    which maps message types to payment processor REST calls.
    """
    if not is_ucp_message(message.type):
        raise HTTPException(
            status_code=400,
            detail=f"Unknown UCP message type '{message.type}'. "
                   f"Supported: {sorted(UCP_MESSAGE_TYPES)}"
        )

    msg_dict = {
        "id": message.id,
        "type": message.type,
        "from": message.from_did,
        "body": message.body,
        "created_time": message.created_time or datetime.now(timezone.utc).isoformat(),
    }

    success, result = await route_ucp_message(msg_dict)

    # Log to message log
    message_log.append({
        "from": message.from_did,
        "to": "ucp://processor",
        "type": message.type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "success": success,
    })

    if not success:
        raise HTTPException(status_code=502, detail=result)

    return {
        "status": "routed",
        "message_id": message.id,
        "type": message.type,
        "result": result,
    }


@app.get("/ucp/message-types")
async def list_ucp_message_types():
    """List all supported UCP message types"""
    return {"ucp_message_types": sorted(UCP_MESSAGE_TYPES)}


def _agent_public_key(env_var: str, dev_placeholder: str) -> str:
    """Resolve an agent public key from the environment.

    Real deployments must provide the key via env; the literal placeholder is a
    local-dev fallback only, and its use is logged loudly so it never ships silently.
    """
    key = os.getenv(env_var)
    if key:
        return key
    logger.warning(
        f"⚠ {env_var} not set — using a non-functional dev placeholder. "
        f"DIDComm signature verification for this agent WILL fail until a real key is provided."
    )
    return dev_placeholder


@app.on_event("startup")
async def auto_register_processor():
    """Auto-register the payment processor as a UCP-capable agent on startup"""
    # Merchant server — owns catalog and checkout sessions
    merchant_agent = {
        "agent_id": "ucp_merchant",
        "agent_type": "merchant",
        "endpoint": "http://localhost:8081/api/v1/ucp",
        "did": "did:key:z6MkUCPMerchant",
        "public_key": _agent_public_key("UCP_MERCHANT_PUBLIC_KEY", "merchant_public_key_placeholder"),
        "capabilities": ["catalog", "checkout_sessions"],
        "ucp_capabilities": [
            "dev.ucp.shopping.checkout",
            "dev.ucp.shopping.ap2_mandate",
            "dev.ucp.shopping.catalog.search",
            "dev.ucp.shopping.catalog.lookup",
        ],
        "ucp_profile_url": "http://localhost:8081/.well-known/ucp",
        "registered_at": datetime.now(timezone.utc).isoformat(),
        "status": "active",
    }
    agent_registry["ucp_merchant"] = merchant_agent

    # Payment processor — owns fraud scoring and payment authorization
    processor_agent = {
        "agent_id": "ucp_payment_processor",
        "agent_type": "payment_network",
        "endpoint": "http://localhost:8080/api/v1",
        "did": "did:key:z6MkUCPProcessor",
        "public_key": _agent_public_key("UCP_PROCESSOR_PUBLIC_KEY", "processor_public_key_placeholder"),
        "capabilities": ["payment_authorization", "fraud_detection", "network_routing"],
        "ucp_capabilities": ["dev.ucp.shopping.ap2_mandate"],
        "ucp_profile_url": "http://localhost:8080/.well-known/ucp",
        "registered_at": datetime.now(timezone.utc).isoformat(),
        "status": "active",
    }
    agent_registry["ucp_payment_processor"] = processor_agent
    logger.info("✓ Merchant server and payment processor auto-registered as UCP agents")


if __name__ == "__main__":
    logger.info("🚀 Starting AP2 A2A Server...")
    logger.info("📡 Agents can register at: POST /agents/register")
    logger.info("📨 Messages routed via: POST /messages/send")
    uvicorn.run(app, host="0.0.0.0", port=9000)
