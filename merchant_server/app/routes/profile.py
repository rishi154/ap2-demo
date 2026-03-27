"""Merchant UCP discovery profile — /.well-known/ucp"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

MERCHANT_PROFILE = {
    "version": "2026-01-23",
    "name": "Demo Merchant",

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

    # Payment is delegated to the processor — the merchant does not handle payment directly.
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
        # Tells buyers which payment processor handles authorization
        "payment_processor": {
            "endpoint": "http://localhost:8080",
            "profile":  "http://localhost:8080/.well-known/ucp",
        },
    },
}


@router.get("/.well-known/ucp")
async def merchant_discovery():
    """Merchant UCP capability discovery profile"""
    return JSONResponse(content=MERCHANT_PROFILE, media_type="application/json")
