"""UCP Discovery Profile — /.well-known/ucp"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

UCP_PROFILE = {
    "ucp_version": "1.0",
    "name": "AP2 Payment Processor",
    "description": "Global Payments UCP-compliant processor with AP2 mandate support",
    "capabilities": [
        "dev.ucp.shopping.catalog.search",
        "dev.ucp.shopping.catalog.lookup",
        "dev.ucp.checkout",
        "dev.ucp.shopping.ap2_mandate",
        "dev.ucp.identity_linking"
    ],
    "services": {
        "catalog": {
            "search_endpoint": "/api/v1/ucp/catalog/search",
            "lookup_endpoint": "/api/v1/ucp/catalog/products/{product_id}",
            "description": "UCP product catalog — search and lookup with pricing, availability, variants"
        },
        "rest": {
            "endpoint": "/api/v1/ucp/checkout-sessions",
            "description": "UCP REST checkout sessions"
        },
        "mcp": {
            "endpoint": "http://localhost:8080",
            "description": "MCP transport — tools for AI agents"
        },
        "a2a": {
            "endpoint": "http://localhost:9000",
            "description": "A2A transport — DIDComm agent messaging"
        }
    },
    "payment_handlers": [
        {
            "id": "ap2",
            "description": "Agent Payments Protocol — cryptographic mandate chain",
            "extension": "dev.ucp.shopping.ap2_mandate"
        },
        {
            "id": "google_pay",
            "description": "Google Pay tokenized payments"
        }
    ],
    "identity": {
        "did_methods": ["did:key"],
        "oauth_authorization_endpoint": "/ucp/identity/authorize"
    }
}


@router.get("/.well-known/ucp")
async def ucp_discovery():
    """UCP capability discovery profile"""
    return JSONResponse(content=UCP_PROFILE, media_type="application/json")
