"""AP2 Payment Processor Backend - Refactored with SRP"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import uvicorn
import logging
import os

from app.config import settings
from app.routes import (
    transactions, users,
    merchants, agents, mandates,
    credentials, a2a_agents, multi_agent_a2a, multi_agent_stream,
    did_resolver, verifiable_credentials, audit, vc_delegation,
    entity_credentials, agent_marketplace, ucp_profile, ucp_checkout,
    autonomous_agent,
)
from app.agent.agent_public_key import router as agent_public_key_router
from app.startup import initialize_database, initialize_agents

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Disable SQLAlchemy engine logs
logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)

app = FastAPI(
    title="AP2 Payment Processor",
    description="Global Payments Agent Payments Protocol Implementation",
    version="0.1.0",
    docs_url="/docs",
    openapi_url="/openapi.json"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all routes
# agent_public_key_router must come before agents.router — its GET /agents/public-key
# would otherwise be swallowed by agents.router's wildcard GET /agents/{agent_id}.
app.include_router(agent_public_key_router, prefix="/api/v1", tags=["ucp-autonomous"])
app.include_router(users.router, prefix="/api/v1/users", tags=["users"])
app.include_router(merchants.router, prefix="/api/v1/merchants", tags=["merchants"])
app.include_router(agent_marketplace.router, prefix="/api/v1/agents", tags=["agent-marketplace"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["agents"])
app.include_router(did_resolver.router, prefix="/api/v1", tags=["did-resolution"])
app.include_router(verifiable_credentials.router, prefix="/api/v1", tags=["verifiable-credentials"])
app.include_router(vc_delegation.router, prefix="/api/v1/vc", tags=["vc-delegation"])
app.include_router(entity_credentials.router, tags=["entity-credentials"])
# A2A-only flow (traditional flow removed for simplicity)
app.include_router(multi_agent_a2a.router, prefix="/api/v1/multi-agent", tags=["multi-agent-a2a"])
app.include_router(multi_agent_stream.router, prefix="/api/v1/multi-agent", tags=["multi-agent-stream"])
app.include_router(a2a_agents.router, prefix="/api/v1", tags=["a2a-agents"])
app.include_router(mandates.router, prefix="/api/v1/mandates", tags=["mandates"])
app.include_router(credentials.router, prefix="/api/v1/credentials", tags=["credentials"])
app.include_router(transactions.router, prefix="/api/v1/transactions", tags=["transactions"])
app.include_router(audit.router, prefix="/api/v1/audit", tags=["audit"])

@app.on_event("startup")
async def startup_event():
    """Initialize application on startup"""
    logger.info("Starting AP2 Payment Processor Backend")
    
    initialize_database()
    initialize_agents()
    # DIDComm bus retired — agents communicate over A2A (a2a-sdk) directly, so there
    # is no standalone registry to register with on startup.

    logger.info("✓ Use /api/v1/users/generate-keys to register users")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down AP2 Payment Processor Backend")

app.include_router(ucp_profile.router, tags=["ucp-discovery"])
app.include_router(ucp_checkout.router, prefix="/api/v1/ucp", tags=["ucp-checkout"])
app.include_router(autonomous_agent.router, prefix="/api/v1", tags=["ucp-autonomous"])

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "AP2 Payment Processor",
        "version": "0.1.0"
    }

@app.get("/")
async def root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/index.html")

@app.get("/public_keys.json")
async def get_public_keys():
    import json
    try:
        with open('public_keys.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Public keys not found")

# Mount static files
if os.path.exists("../ap2_frontend_updated"):
    app.mount("/", StaticFiles(directory="../ap2_frontend_updated", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
