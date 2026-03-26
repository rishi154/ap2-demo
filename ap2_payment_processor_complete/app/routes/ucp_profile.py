"""UCP Discovery Profile — /.well-known/ucp"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

UCP_PROFILE = {
    # version: YYYY-MM-DD per UCP spec
    "version": "2026-01-23",
    "name": "AP2 Payment Processor",

    # capabilities: object keyed by capability name, each entry requires spec + schema URLs
    "capabilities": {
        "dev.ucp.shopping.checkout": {
            "spec":   "https://ucp.dev/latest/specification/checkout/",
            "schema": "https://ucp.dev/latest/schemas/shopping/checkout.json",
        },
        "dev.ucp.shopping.ap2_mandate": {
            "spec":    "https://ucp.dev/latest/specification/ucp-and-ap2/",
            "schema":  "https://ucp.dev/latest/schemas/shopping/ap2_mandate.json",
            "extends": "dev.ucp.shopping.checkout",
        },
        "dev.ucp.shopping.catalog.search": {
            "spec":   "https://ucp.dev/draft/specification/catalog/search/",
            "schema": "https://ucp.dev/draft/schemas/shopping/catalog/search.json",
        },
        "dev.ucp.shopping.catalog.lookup": {
            "spec":   "https://ucp.dev/draft/specification/catalog/lookup/",
            "schema": "https://ucp.dev/draft/schemas/shopping/catalog/lookup.json",
        },
    },

    # payment_handlers: object keyed by handler id; each requires id, version, spec, schema
    "payment_handlers": {
        "dev.ucp.ap2": {
            "id":      "dev.ucp.ap2",
            "version": "2026-01-23",
            "spec":    "https://ucp.dev/latest/specification/ucp-and-ap2/",
            "schema":  "https://ucp.dev/latest/schemas/payment-handlers/ap2.json",
        },
    },

    # signing_keys: JWK public keys for signature verification — empty in demo (no real keys)
    "signing_keys": [],

    "services": {
        "rest": {
            "endpoint": "/api/v1/ucp/checkout-sessions",
        },
        "a2a": {
            "endpoint": "http://localhost:9000",
        },
        "catalog": {
            "search_endpoint": "/api/v1/ucp/catalog/search",
            "lookup_endpoint": "/api/v1/ucp/catalog/lookup",
        },
    },
}


@router.get("/.well-known/ucp")
async def ucp_discovery():
    """UCP capability discovery profile"""
    return JSONResponse(content=UCP_PROFILE, media_type="application/json")
