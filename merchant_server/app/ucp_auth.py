"""UCP request authentication for the Merchant Server.

Verifies ECDSA-P256 request signatures from callers, supporting both forms of the
UCP-Agent header:

  UCP-Agent: profile="https://agent.example/.well-known/ucp"   (UCP spec)
      → fetch the caller's profile, verify the signature against its `keys` JWK Set.
  UCP-Agent: did=did:key:z...                                  (legacy, backward-compat)
      → verify against the key embedded in the did:key.
"""
import logging
from typing import Optional

import base58
import httpx
from fastapi import HTTPException, Request
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.exceptions import InvalidSignature

from app.jwk_utils import jwk_to_public_key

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


def _verify_with_key(public_key, raw_body: bytes, signature_hex: str) -> bool:
    try:
        der_sig = _p1363_to_der(bytes.fromhex(signature_hex))
        public_key.verify(der_sig, raw_body, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"[MERCHANT-AUTH] Verification error: {exc}")
        return False


def _parse_ucp_agent(ucp_agent: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    """Return (kind, value): ("profile", url) | ("did", did) | (None, None)."""
    if not ucp_agent:
        return None, None
    for part in ucp_agent.split(","):
        part = part.strip()
        if part.startswith("profile="):
            return "profile", part[len("profile="):].strip().strip('"')
        if part.startswith("did="):
            return "did", part[len("did="):].strip().strip('"')
    return None, None


def _extract_did(ucp_agent: Optional[str]) -> Optional[str]:
    """Backward-compat: return the did:key from a UCP-Agent header, or None.

    Kept for callers (e.g. sessions.py mandate-signer verification) that need the
    caller DID specifically; returns None for the spec `profile="url"` form.
    """
    kind, value = _parse_ucp_agent(ucp_agent)
    return value if kind == "did" else None


async def _fetch_profile_keys(profile_url: str) -> list:
    """Fetch a caller's UCP profile and return its `keys` as EC public keys.

    Separated out so tests can stub the network fetch.
    """
    async with httpx.AsyncClient(timeout=5) as client:
        resp = await client.get(profile_url)
        resp.raise_for_status()
        profile = resp.json()
    keys = []
    for jwk in profile.get("keys", []):
        try:
            keys.append(jwk_to_public_key(jwk))
        except Exception as exc:  # noqa: BLE001
            logger.debug(f"[MERCHANT-AUTH] skipping unusable JWK: {exc}")
    return keys


async def enforce_ucp_auth(
    request: Request,
    ucp_agent: Optional[str],
    x_signature: Optional[str],
) -> Optional[str]:
    """Verify request signing on merchant mutating endpoints (both UCP-Agent forms).

    - agent + signature → verify against the profile's JWKs (spec) or the did:key
      (legacy); reject 401 if it doesn't verify.
    - agent, no signature → allow with warning (A2A/transport-authenticated compat).
    - no agent → allow (anonymous caller).
    """
    kind, value = _parse_ucp_agent(ucp_agent)

    if value and x_signature:
        raw_body = await request.body()

        if kind == "did":
            ok = _verify_with_key(_resolve_did_key(value), raw_body, x_signature)
        else:  # profile
            keys = await _fetch_profile_keys(value)
            if not keys:
                logger.warning(f"[MERCHANT-AUTH] no usable keys in profile {value}")
                raise HTTPException(status_code=401, detail="No verification keys in caller profile")
            ok = any(_verify_with_key(k, raw_body, x_signature) for k in keys)

        if not ok:
            logger.warning(f"[MERCHANT-AUTH] Invalid signature ({kind}) — {value[:40]}...")
            raise HTTPException(status_code=401, detail="Invalid request signature")
        logger.info(f"[MERCHANT-AUTH] Verified ({kind}) — {value[:40]}...")

    elif value and not x_signature:
        logger.warning(f"[MERCHANT-AUTH] agent present, no signature (compat) — {value[:40]}...")

    return value
