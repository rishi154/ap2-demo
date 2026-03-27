"""UCP request authentication for the Merchant Server.

Verifies ECDSA-P256 request signatures from registered buyers.

The DID is did:key — the public key is embedded in the DID itself, so no
external lookup or database is needed. The merchant server can verify
signatures entirely from the DID + signature headers alone.
"""
import logging
from typing import Optional

import base58
from fastapi import HTTPException, Request
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.exceptions import InvalidSignature

logger = logging.getLogger(__name__)


def _resolve_did_key(did: str):
    """Decode public key directly from a did:key DID. No external call needed."""
    if not did.startswith("did:key:z"):
        raise ValueError(f"Unsupported DID method: {did[:30]}")
    encoded = did[9:]                        # strip "did:key:z"
    decoded = base58.b58decode(encoded)
    public_key_bytes = decoded[2:]           # strip 2-byte multicodec prefix
    return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public_key_bytes)


def _p1363_to_der(sig_bytes: bytes) -> bytes:
    """Convert IEEE P1363 (raw r||s, 64 bytes) to DER."""
    if len(sig_bytes) != 64:
        raise ValueError(f"Expected 64-byte P1363 signature, got {len(sig_bytes)}")
    r = int.from_bytes(sig_bytes[:32], "big")
    s = int.from_bytes(sig_bytes[32:], "big")
    return encode_dss_signature(r, s)


def _verify_body_signature(did: str, raw_body: bytes, signature_hex: str) -> bool:
    try:
        public_key = _resolve_did_key(did)
        sig_bytes = bytes.fromhex(signature_hex)
        der_sig = _p1363_to_der(sig_bytes)
        public_key.verify(der_sig, raw_body, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False
    except Exception as exc:
        logger.debug(f"[MERCHANT-AUTH] Verification error for {did[:30]}...: {exc}")
        return False


def _extract_did(ucp_agent: Optional[str]) -> Optional[str]:
    if not ucp_agent:
        return None
    for part in ucp_agent.split(","):
        part = part.strip()
        if part.startswith("did="):
            return part[4:].strip('"')
    return None


async def enforce_ucp_auth(
    request: Request,
    ucp_agent: Optional[str],
    x_signature: Optional[str],
) -> Optional[str]:
    """Verify DID-based request signing on merchant mutating endpoints.

    - DID + signature present  → verify; reject 401 if invalid
    - DID present, no signature → allow with warning (A2A compat)
    - No DID                    → allow (anonymous caller)
    """
    caller_did = _extract_did(ucp_agent)

    if caller_did and x_signature:
        raw_body = await request.body()
        if not _verify_body_signature(caller_did, raw_body, x_signature):
            logger.warning(f"[MERCHANT-AUTH] Invalid signature from {caller_did[:30]}...")
            raise HTTPException(status_code=401, detail="Invalid request signature")
        logger.info(f"[MERCHANT-AUTH] Verified — {caller_did[:30]}...")

    elif caller_did and not x_signature:
        logger.warning(f"[MERCHANT-AUTH] DID present, no signature (A2A compat) — {caller_did[:30]}...")

    return caller_did
