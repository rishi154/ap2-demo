"""UCP Discovery Profile — /.well-known/ucp"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

UCP_PROFILE = {
    "version": "2026-01-23",
    "name": "AP2 Payment Processor",

    # The processor does not expose checkout or catalog capabilities directly.
    # Those belong to the Merchant Server (port 8081).
    # The processor handles payment authorization and AP2 mandate management.
    "capabilities": {
        "dev.ucp.shopping.ap2_mandate": {
            "spec":   "https://ucp.dev/latest/specification/ucp-and-ap2/",
            "schema": "https://ucp.dev/latest/schemas/shopping/ap2_mandate.json",
        },
    },

    "payment_handlers": {
        "dev.ucp.ap2": {
            "id":      "dev.ucp.ap2",
            "version": "2026-01-23",
            "spec":    "https://ucp.dev/latest/specification/ucp-and-ap2/",
            "schema":  "https://ucp.dev/latest/schemas/payment-handlers/ap2.json",
        },
    },

    "signing_keys": [],

    "services": {
        # Called by the Merchant Server at session completion — not by the buyer directly
        "payment": {
            "authorize_endpoint": "/api/v1/payments/authorize",
            "fraud_preview_endpoint": "/api/v1/payments/fraud-preview",
        },
        # Mandate endpoints — called directly by the buyer's browser
        "mandates": {
            "intent_endpoint": "/api/v1/ucp/mandates/intent",
            "cart_endpoint":   "/api/v1/ucp/mandates/cart",
        },
    },
}


@router.get("/.well-known/ucp")
async def ucp_discovery():
    """UCP capability discovery profile"""
    return JSONResponse(content=UCP_PROFILE, media_type="application/json")
