"""Server-side SD-JWT builder — used by the autonomous agent for Flow 5.

Builds L3a (PaymentMandate) and L3b (CheckoutMandate) SD-JWTs signed
with the shopping agent's own ECDSA P-256 key.

Wire format matches the browser buildSDJWT() exactly:
    <headerB64>.<payloadB64>.<sigB64>~<disc1>~<disc2>~
"""
import base64
import hashlib
import json
import os
import time
import uuid
from typing import Any

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _b64url_str(s: str) -> str:
    return _b64url(s.encode())


def _sha256_b64url(s: str) -> str:
    return _b64url(hashlib.sha256(s.encode()).digest())


def _sign_jwt(signing_input: str, private_key: ec.EllipticCurvePrivateKey) -> str:
    """Sign header.payload with ES256, return base64url P1363 (r||s) signature."""
    der_sig = private_key.sign(signing_input.encode(), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der_sig)
    raw = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return _b64url(raw)


def _build_sd_jwt(
    payload: dict,
    disclosable_claims: dict[str, Any],
    issuer_did: str,
    private_key: ec.EllipticCurvePrivateKey,
) -> str:
    """Build and sign an SD-JWT.

    payload            — non-disclosable claims merged into JWT body (plus auto iss/iat)
    disclosable_claims — { name: value } — each wrapped in a salted disclosure
    issuer_did         — becomes the iss claim
    private_key        — signs the JWT header.payload
    """
    disclosures: list[str] = []
    sd_hashes: list[str] = []

    for name, value in disclosable_claims.items():
        salt = uuid.uuid4().hex
        d_json = json.dumps([salt, name, value], separators=(",", ":"))
        d_b64  = _b64url_str(d_json)
        disclosures.append(d_b64)
        sd_hashes.append(_sha256_b64url(d_b64))

    now = int(time.time())
    full_payload = {
        "iss":    issuer_did,
        "iat":    now,
        **payload,
        "_sd":    sd_hashes,
        "_sd_alg": "sha-256",
    }

    h   = _b64url_str(json.dumps({"alg": "ES256", "typ": "sd+jwt"}, separators=(",", ":")))
    p   = _b64url_str(json.dumps(full_payload, separators=(",", ":")))
    sig = _sign_jwt(f"{h}.{p}", private_key)

    return f"{h}.{p}.{sig}~" + "~".join(disclosures) + "~"


# ---------------------------------------------------------------------------
# Public API — called by the autonomous agent route
# ---------------------------------------------------------------------------

def build_l3_mandates(
    session_id: str,
    intent: str,
    amount_minor_units: int,
    l2_sd_jwt: str,
    agent_did: str,
    agent_private_key: ec.EllipticCurvePrivateKey,
) -> dict:
    """Build paired L3a (PaymentMandate) and L3b (CheckoutMandate) SD-JWTs.

    The transaction_id is the cross-reference anchor:
        L3b.checkout_hash = sha256(transaction_id)
    Both are signed by the agent's own key (not the user's key).

    Returns {
        "l3a": <sd-jwt string>,
        "l3b": <sd-jwt string>,
        "transaction_id": <uuid string>,
    }
    """
    transaction_id = str(uuid.uuid4())
    l2_hash        = _sha256_b64url(l2_sd_jwt.split("~")[0])   # sha256 of JWT token part
    checkout_hash  = _sha256_b64url(transaction_id)            # cross-reference

    exp5min = int(time.time()) + 300

    l3a = _build_sd_jwt(
        payload={
            "exp":            exp5min,
            "vct":            "PaymentMandate",
            "transaction_id": transaction_id,
            "l2_sd_hash":     l2_hash,
        },
        disclosable_claims={
            "card_network": "VISA",
            "amount":       amount_minor_units,
            "currency":     "USD",
        },
        issuer_did=agent_did,
        private_key=agent_private_key,
    )

    l3b = _build_sd_jwt(
        payload={
            "exp":           exp5min,
            "vct":           "CheckoutMandate",
            "checkout_hash": checkout_hash,
            "session_id":    session_id,
            "l2_sd_hash":    l2_hash,
        },
        disclosable_claims={
            "intent":   intent,
            "amount":   amount_minor_units,
            "currency": "USD",
        },
        issuer_did=agent_did,
        private_key=agent_private_key,
    )

    return {
        "l3a":            l3a,
        "l3b":            l3b,
        "transaction_id": transaction_id,
    }
