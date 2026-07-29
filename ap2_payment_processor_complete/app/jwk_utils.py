"""EC public key -> JWK (RFC 7517) with an RFC 7638 thumbprint kid.

Used to publish verification keys in the UCP discovery profile (/.well-known/ucp),
whose `keys` array is a JWK Set that consumers use to verify the business's
signatures. P-256 (ES256) only, which is what this stack signs with.
"""
from __future__ import annotations

import base64
import hashlib
import json

from cryptography.hazmat.primitives.asymmetric import ec


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def public_key_to_jwk(
    public_key: ec.EllipticCurvePublicKey, use: str = "sig", alg: str = "ES256"
) -> dict:
    """Convert an EC P-256 public key to a JWK with an RFC 7638 thumbprint `kid`."""
    numbers = public_key.public_numbers()
    x = _b64u(numbers.x.to_bytes(32, "big"))
    y = _b64u(numbers.y.to_bytes(32, "big"))

    # RFC 7638: SHA-256 over the required members in lexicographic order.
    thumbprint_input = json.dumps(
        {"crv": "P-256", "kty": "EC", "x": x, "y": y},
        separators=(",", ":"), sort_keys=True,
    ).encode()
    kid = _b64u(hashlib.sha256(thumbprint_input).digest())

    return {"kty": "EC", "crv": "P-256", "x": x, "y": y, "kid": kid, "alg": alg, "use": use}
