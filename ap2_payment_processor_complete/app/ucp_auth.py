"""UCP request authentication — DID-based signing (Option 2).

Endpoints that mutate state (POST/PUT) accept an optional X-Signature header.
The signature must be an IEEE P1363 ECDSA-P256-SHA256 signature over the raw
request body bytes, hex-encoded — exactly what Web Crypto `crypto.subtle.sign`
produces with { name: 'ECDSA', hash: 'SHA-256' }.

Rules:
  - DID present + signature present  → verify; reject (401) if invalid.
  - DID present + no signature        → allow with a warning (A2A compat).
  - No DID                            → allow (anonymous; caller identity unknown).
"""
import logging
from typing import Optional

from fastapi import HTTPException, Request
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.exceptions import InvalidSignature

from app.crypto_utils import KeyManager
from app.did_utils import resolve_did_to_public_key

logger = logging.getLogger(__name__)


def _p1363_to_der(sig_bytes: bytes) -> bytes:
    """Convert IEEE P1363 (raw r||s, 64 bytes for P-256) to DER."""
    if len(sig_bytes) != 64:
        raise ValueError(f"Expected 64-byte P1363 signature, got {len(sig_bytes)}")
    r = int.from_bytes(sig_bytes[:32], "big")
    s = int.from_bytes(sig_bytes[32:], "big")
    return encode_dss_signature(r, s)


def _verify_body_signature(did: str, raw_body: bytes, signature_hex: str) -> bool:
    """Verify that signature_hex (P1363 hex) was produced over raw_body by DID owner."""
    try:
        public_key_pem = resolve_did_to_public_key(did)
        public_key = KeyManager.load_public_key(public_key_pem)
        sig_bytes = bytes.fromhex(signature_hex)
        der_sig = _p1363_to_der(sig_bytes)
        public_key.verify(der_sig, raw_body, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False
    except Exception as exc:
        logger.debug(f"[UCP-AUTH] Verification error for {did[:30]}...: {exc}")
        return False


def _extract_did(ucp_agent: Optional[str]) -> Optional[str]:
    """Parse did= from UCP-Agent RFC 8941 dictionary header."""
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
    """Enforce DID-based request signing on UCP mutating endpoints.

    Returns the caller DID (or None when no DID header is present).
    Raises HTTP 401 when a signature is provided but fails verification.
    """
    caller_did = _extract_did(ucp_agent)

    if caller_did and x_signature:
        raw_body = await request.body()
        if not _verify_body_signature(caller_did, raw_body, x_signature):
            logger.warning(f"[UCP-AUTH] Invalid signature from {caller_did[:30]}...")
            raise HTTPException(status_code=401, detail="Invalid request signature")
        logger.info(f"[UCP-AUTH] Verified — {caller_did[:30]}...")

    elif caller_did and not x_signature:
        logger.warning(
            f"[UCP-AUTH] DID present but no signature (A2A compat) — {caller_did[:30]}..."
        )

    return caller_did
