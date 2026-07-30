"""P1 — Merchant-side AP2 CartMandate signing.

The merchant **cryptographically attests** the cart (contents + price) with a real EC
key, producing a `merchant_authorization` SD-JWT — replacing the demo HMAC
`checkoutSignature`. Format matches the processor's
`ap2_spec/authorization.verify_cart_authorization` (SD-JWT, ES256, vct=CartMandate,
claims cart_id/amount/currency/merchant_name), so the processor can verify it.

Merchant key from MERCHANT_SIGNING_PRIVATE_KEY_PEM / MERCHANT_DID; when unset, carts
are left unsigned (dev) and the processor treats them as unattested.
"""
from __future__ import annotations

import base64
import json
import os
import time

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.serialization import load_pem_private_key

_DEFAULT_TTL = 600


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _sign_es256_p1363(signing_input: str, private_key: ec.EllipticCurvePrivateKey) -> str:
    der = private_key.sign(signing_input.encode(), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    return _b64u(r.to_bytes(32, "big") + s.to_bytes(32, "big"))


def sign_cart_authorization(
    cart_id: str,
    amount: float,
    currency: str,
    merchant_name: str,
    merchant_did: str,
    merchant_private_key: ec.EllipticCurvePrivateKey,
    ttl_seconds: int = _DEFAULT_TTL,
) -> str:
    """Return a merchant_authorization SD-JWT over the cart (processor-verifiable)."""
    now = int(time.time())
    payload = {
        "iss": merchant_did,
        "iat": now,
        "exp": now + ttl_seconds,
        "vct": "CartMandate",
        "cart_id": cart_id,
        "amount": amount,
        "currency": currency,
        "merchant_name": merchant_name,
        "_sd": [],
        "_sd_alg": "sha-256",
    }
    h = _b64u(json.dumps({"alg": "ES256", "typ": "sd+jwt"}, separators=(",", ":")).encode())
    p = _b64u(json.dumps(payload, separators=(",", ":")).encode())
    sig = _sign_es256_p1363(f"{h}.{p}", merchant_private_key)
    return f"{h}.{p}.{sig}~"


def merchant_signing_config():
    """(merchant_did, private_key) from env, or (None, None) if not configured."""
    pem = os.getenv("MERCHANT_SIGNING_PRIVATE_KEY_PEM")
    did = os.getenv("MERCHANT_DID")
    if not pem or not did:
        return None, None
    return did, load_pem_private_key(pem.encode(), password=None)
