"""
Template for creating A2A-compatible agents
Copy this file and customize for your agent
"""
from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn
import httpx
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Agent Configuration
AGENT_ID = "my_agent"
AGENT_TYPE = "custom"
AGENT_PORT = 8001
AGENT_DID = "did:key:z6Mk..."  # Your agent's DID
AGENT_PUBLIC_KEY = "-----BEGIN PUBLIC KEY-----\n...\n-----END PUBLIC KEY-----"
A2A_SERVER_URL = "http://localhost:9000"

app = FastAPI(title=f"{AGENT_ID} Agent")

class A2AMessage(BaseModel):
    from_did: str
    to_did: str
    message_type: str
    body: dict
    signature: str

@app.on_event("startup")
async def register_with_a2a_server():
    """Register this agent with A2A server on startup"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{A2A_SERVER_URL}/agents/register",
                json={
                    "agent_id": AGENT_ID,
                    "agent_type": AGENT_TYPE,
                    "endpoint": f"http://localhost:{AGENT_PORT}/receive",
                    "did": AGENT_DID,
                    "public_key": AGENT_PUBLIC_KEY,
                    "capabilities": ["process_data", "custom_capability"]
                }
            )
            if response.status_code == 200:
                logger.info(f"✓ Registered with A2A server: {AGENT_ID}")
            else:
                logger.error(f"✗ Registration failed: {response.text}")
    except Exception as e:
        logger.error(f"✗ Could not connect to A2A server: {e}")

@app.post("/receive")
async def receive_message(message: A2AMessage):
    """Receive A2A message"""
    logger.info(f"📨 Received message: {message.message_type} from {message.from_did[:20]}...")
    
    # Process message based on type
    if message.message_type == "request":
        result = process_request(message.body)
        return {"status": "processed", "result": result}
    
    elif message.message_type == "forward":
        # Forward to another agent
        await send_to_next_agent(message.body)
        return {"status": "forwarded"}
    
    else:
        return {"status": "unknown_message_type"}

def process_request(data: dict):
    """Process incoming request - customize this"""
    logger.info(f"Processing: {data}")
    # Your agent logic here
    return {"processed": True, "data": data}

async def send_to_next_agent(data: dict):
    """Send message to another agent via A2A server"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{A2A_SERVER_URL}/messages/send",
                json={
                    "from_did": AGENT_DID,
                    "to_did": "did:key:next_agent",  # Target agent DID
                    "message_type": "request",
                    "body": data,
                    "signature": "signature_here"
                }
            )
            logger.info(f"✓ Message sent to next agent")
    except Exception as e:
        logger.error(f"✗ Failed to send message: {e}")

if __name__ == "__main__":
    logger.info(f"🚀 Starting {AGENT_ID} agent on port {AGENT_PORT}")
    uvicorn.run(app, host="0.0.0.0", port=AGENT_PORT)
