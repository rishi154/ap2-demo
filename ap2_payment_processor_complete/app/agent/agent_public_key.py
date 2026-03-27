"""Expose the shopping agent's public key / DID for Flow 5 (UCP + Agent VI).

The browser fetches the agent's DID and JWK so it can embed them in
the L2 IntentMandate cnf.jwk field — delegating authority to this agent
rather than to the user's own key (Immediate Mode).
"""
from fastapi import APIRouter, HTTPException
from app.agent.agent_key_loader import load_agent_keys
import base64
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


def _public_key_to_jwk(public_key) -> dict:
    """Convert an EC P-256 public key to JWK (x/y components, base64url)."""
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    # Get uncompressed point bytes: 0x04 || x(32) || y(32)
    raw = public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    x_bytes = raw[1:33]
    y_bytes = raw[33:65]

    def b64url(b: bytes) -> str:
        return base64.urlsafe_b64encode(b).decode().rstrip("=")

    return {
        "kty": "EC",
        "crv": "P-256",
        "x":   b64url(x_bytes),
        "y":   b64url(y_bytes),
    }


@router.get("/agents/public-key")
async def get_agent_public_key():
    """Return the shopping agent's DID and public key JWK.

    Used by the browser in Flow 5 to embed the agent key in L2's cnf.jwk
    so the server-side agent (not the user) signs L3a and L3b.
    """
    try:
        keys = load_agent_keys("system_shopping_agent")
        jwk  = _public_key_to_jwk(keys["public_key"])
        return {
            "agent_id":  keys["agent_id"],
            "agent_did": keys["agent_did"],
            "agent_type": keys["agent_type"],
            "public_key_jwk": jwk,
        }
    except Exception as exc:
        logger.error(f"[AGENT-PUBLIC-KEY] {exc}")
        raise HTTPException(
            status_code=503,
            detail=f"Agent not initialised: {exc}. Register the shopping agent first."
        )
