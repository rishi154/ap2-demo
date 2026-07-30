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


def _b64u_decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def jwk_to_public_key(jwk: dict) -> ec.EllipticCurvePublicKey:
    """Convert a P-256 EC JWK (RFC 7517) back to an EC public key."""
    if jwk.get("kty") != "EC" or jwk.get("crv") != "P-256":
        raise ValueError(f"unsupported JWK (need EC/P-256): kty={jwk.get('kty')} crv={jwk.get('crv')}")
    x = int.from_bytes(_b64u_decode(jwk["x"]), "big")
    y = int.from_bytes(_b64u_decode(jwk["y"]), "big")
    return ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()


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
