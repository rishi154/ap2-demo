"""Merchant UCP discovery profile — /.well-known/ucp

Conforms to the UCP business profile shape (github.com/Universal-Commerce-Protocol/ucp,
source/schemas/profile.json): a top-level `ucp` metadata object + a `keys` JWK Set.
Declares only capabilities the merchant actually implements: checkout, catalog, and
the AP2 mandate extension. Payment authorization is delegated to the processor.
"""
import logging
import os

from cryptography.hazmat.primitives.serialization import load_pem_public_key
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.jwk_utils import public_key_to_jwk

router = APIRouter()
logger = logging.getLogger(__name__)

UCP_VERSION = os.getenv("UCP_VERSION", "2026-04-08")
# The merchant's own A2A agent (Agent Card at /.well-known/agent-card.json).
MERCHANT_A2A_URL = os.getenv("MERCHANT_A2A_URL", "http://localhost:9110")
PROCESSOR_URL = os.getenv("PROCESSOR_URL", "http://localhost:8080")


def _signing_keys() -> list:
    """JWK Set (RFC 7517) for the merchant's signing key.

    Real deployments set MERCHANT_UCP_SIGNING_PUBLIC_KEY_PEM; absent that an empty
    set is published (spec-shaped, but no verification key).
    """
    pem = os.getenv("MERCHANT_UCP_SIGNING_PUBLIC_KEY_PEM")
    if not pem:
        logger.warning(
            "MERCHANT_UCP_SIGNING_PUBLIC_KEY_PEM not set — /.well-known/ucp publishes no keys"
        )
        return []
    try:
        return [public_key_to_jwk(load_pem_public_key(pem.encode()))]
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to publish merchant signing key as JWK: %s", exc)
        return []


def build_merchant_profile() -> dict:
    """Build the merchant UCP business profile served at /.well-known/ucp."""
    return {
        "ucp": {
            "version": UCP_VERSION,
            "name": "Demo Merchant",
            "capabilities": {
                "dev.ucp.shopping.checkout": {
                    "spec": "https://ucp.dev/latest/specification/checkout/",
                    "schema": "https://ucp.dev/latest/schemas/shopping/checkout.json",
                },
                "dev.ucp.shopping.ap2_mandate": {
                    "spec": "https://ucp.dev/latest/specification/ucp-and-ap2/",
                    "schema": "https://ucp.dev/latest/schemas/shopping/ap2_mandate.json",
                    "extends": "dev.ucp.shopping.checkout",
                },
                "dev.ucp.shopping.catalog.search": {
                    "spec": "https://ucp.dev/latest/specification/catalog/search/",
                    "schema": "https://ucp.dev/latest/schemas/shopping/catalog/search.json",
                },
                "dev.ucp.shopping.catalog.lookup": {
                    "spec": "https://ucp.dev/latest/specification/catalog/lookup/",
                    "schema": "https://ucp.dev/latest/schemas/shopping/catalog/lookup.json",
                },
            },
            # The merchant delegates payment to the processor's AP2 handler.
            "payment_handlers": {
                "dev.ucp.ap2": {
                    "id": "dev.ucp.ap2",
                    "version": UCP_VERSION,
                    "spec": "https://ucp.dev/latest/specification/ucp-and-ap2/",
                    "schema": "https://ucp.dev/latest/schemas/payment-handlers/ap2.json",
                },
            },
            "services": {
                "rest": {"endpoint": "/api/v1/ucp/checkout-sessions"},
                # Real A2A transport binding: the merchant's a2a-sdk Agent Card.
                "a2a": {"agent_card": f"{MERCHANT_A2A_URL}/.well-known/agent-card.json"},
                "catalog": {
                    "search_endpoint": "/api/v1/ucp/catalog/search",
                    "lookup_endpoint": "/api/v1/ucp/catalog/lookup",
                },
                "payment_processor": {
                    "endpoint": PROCESSOR_URL,
                    "profile": f"{PROCESSOR_URL}/.well-known/ucp",
                },
            },
        },
        "keys": _signing_keys(),
    }


@router.get("/.well-known/ucp")
async def merchant_discovery():
    """Merchant UCP capability discovery profile."""
    return JSONResponse(content=build_merchant_profile(), media_type="application/json")
