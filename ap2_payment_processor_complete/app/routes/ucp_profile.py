"""UCP Discovery Profile — /.well-known/ucp

Conforms to the UCP business profile shape (github.com/Universal-Commerce-Protocol/ucp,
source/schemas/profile.json): a top-level `ucp` metadata object + a `keys` JWK Set
(RFC 7517) that consumers use to verify this business's signatures.
"""
import logging
import os

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.jwk_utils import public_key_to_jwk

router = APIRouter()
logger = logging.getLogger(__name__)

# Date-based UCP profile version (YYYY-MM-DD), per the spec.
UCP_VERSION = os.getenv("UCP_VERSION", "2026-04-08")


def _signing_keys() -> list:
    """JWK Set for the processor's signing key.

    Real deployments set UCP_SIGNING_PUBLIC_KEY_PEM (PEM of the processor's EC P-256
    public key); it is published as a JWK so UCP consumers can verify signatures.
    Absent that, an empty set is published (spec-shaped, but no verification key).
    """
    pem = os.getenv("UCP_SIGNING_PUBLIC_KEY_PEM")
    if not pem:
        logger.warning(
            "UCP_SIGNING_PUBLIC_KEY_PEM not set — /.well-known/ucp publishes no verification keys"
        )
        return []
    try:
        from app.crypto_utils import KeyManager

        return [public_key_to_jwk(KeyManager.load_public_key(pem))]
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to publish UCP signing key as JWK: %s", exc)
        return []


def build_ucp_profile() -> dict:
    """Build the UCP business profile document served at /.well-known/ucp."""
    return {
        "ucp": {
            "version": UCP_VERSION,
            "name": "AP2 Payment Processor",
            # Capabilities/payment_handlers are keyed by reverse-domain name.
            # The processor owns payment authorization + AP2 mandates; checkout and
            # catalog capabilities live on the Merchant Server.
            "capabilities": {
                "dev.ucp.shopping.ap2_mandate": {
                    "spec": "https://ucp.dev/latest/specification/ucp-and-ap2/",
                    "schema": "https://ucp.dev/latest/schemas/shopping/ap2_mandate.json",
                },
            },
            "payment_handlers": {
                "dev.ucp.ap2": {
                    "id": "dev.ucp.ap2",
                    "version": UCP_VERSION,
                    "spec": "https://ucp.dev/latest/specification/ucp-and-ap2/",
                    "schema": "https://ucp.dev/latest/schemas/payment-handlers/ap2.json",
                },
            },
            "services": {
                "payment": {
                    "authorize_endpoint": "/api/v1/payments/authorize",
                    "fraud_preview_endpoint": "/api/v1/payments/fraud-preview",
                },
                "mandates": {
                    "intent_endpoint": "/api/v1/ucp/mandates/intent",
                    "cart_endpoint": "/api/v1/ucp/mandates/cart",
                },
            },
        },
        # JWK Set (RFC 7517) — replaces the old non-spec `signing_keys: []`.
        "keys": _signing_keys(),
    }


@router.get("/.well-known/ucp")
async def ucp_discovery():
    """UCP capability discovery profile."""
    return JSONResponse(content=build_ucp_profile(), media_type="application/json")
