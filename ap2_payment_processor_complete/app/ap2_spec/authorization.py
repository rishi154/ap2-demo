"""Crypto for AP2 mandate authorizations, reusing the stack's SD-JWT engine.

AP2 signs mandates as SD-JWT / KB-SD-JWT (ES256, vct, cnf, selective disclosure) —
the same scheme as app/mandate_verifier.py. So we produce/verify the AP2
authorization fields with the existing primitives:

  CartMandate.merchant_authorization  — SD-JWT (vct=CartMandate)   signed by the merchant
  PaymentMandate.user_authorization   — SD-JWT (vct=PaymentMandate) signed by the user (did:key)

Verification also binds the SD-JWT claims to the mandate contents (id/amount/currency),
so a signature over a different cart/payment is rejected.

NOTE (interop): this matches AP2's *scheme*; byte-level interop with the AP2 reference
samples additionally requires their exact claim layout — tracked as a follow-up.
"""
from __future__ import annotations

import time
from typing import Tuple

import base58
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.agent.sd_jwt_builder import _build_sd_jwt
from app.mandate_verifier import _resolve_did_key, _verify_mandate

from .mandate import CartMandate, PaymentMandate

# multicodec prefix for a P-256 public key (0x1200 as unsigned varint) — matches
# the 2-byte prefix that mandate_verifier._resolve_did_key strips.
_P256_MULTICODEC = bytes([0x80, 0x24])
_DEFAULT_TTL_SECONDS = 600


def public_key_to_did_key(public_key: ec.EllipticCurvePublicKey) -> str:
    """Encode an EC P-256 public key as a did:key (compressed point, base58btc)."""
    point = public_key.public_bytes(Encoding.X962, PublicFormat.CompressedPoint)
    return "did:key:z" + base58.b58encode(_P256_MULTICODEC + point).decode()


# --------------------------------------------------------------------------- #
# Sign
# --------------------------------------------------------------------------- #

def sign_cart_authorization(
    cart: CartMandate,
    merchant_did: str,
    merchant_private_key: ec.EllipticCurvePrivateKey,
    ttl_seconds: int = _DEFAULT_TTL_SECONDS,
) -> str:
    """Sign the CartMandate and set/return its merchant_authorization SD-JWT."""
    total = cart.contents.payment_request.details.total.amount
    sd_jwt = _build_sd_jwt(
        payload={
            "exp": int(time.time()) + ttl_seconds,
            "vct": "CartMandate",
            "cart_id": cart.contents.id,
            "amount": total.value,
            "currency": total.currency,
            "merchant_name": cart.contents.merchant_name,
        },
        disclosable_claims={},
        issuer_did=merchant_did,
        private_key=merchant_private_key,
    )
    cart.merchant_authorization = sd_jwt
    return sd_jwt


def sign_payment_authorization(
    payment: PaymentMandate,
    user_did: str,
    user_private_key: ec.EllipticCurvePrivateKey,
    ttl_seconds: int = _DEFAULT_TTL_SECONDS,
) -> str:
    """Sign the PaymentMandate and set/return its user_authorization SD-JWT."""
    pmc = payment.payment_mandate_contents
    total = pmc.payment_details_total.amount
    sd_jwt = _build_sd_jwt(
        payload={
            "exp": int(time.time()) + ttl_seconds,
            "vct": "PaymentMandate",
            "payment_mandate_id": pmc.payment_mandate_id,
            "amount": total.value,
            "currency": total.currency,
        },
        disclosable_claims={},
        issuer_did=user_did,
        private_key=user_private_key,
    )
    payment.user_authorization = sd_jwt
    return sd_jwt


# --------------------------------------------------------------------------- #
# Verify
# --------------------------------------------------------------------------- #

def _bind(claims: dict, expected: dict) -> Tuple[bool, dict]:
    for key, want in expected.items():
        got = claims.get(key)
        if got != want:
            return False, {"error": f"authorization not bound to mandate: {key}={got!r} != {want!r}"}
    return True, claims


def verify_cart_authorization(
    cart: CartMandate, merchant_public_key: ec.EllipticCurvePublicKey
) -> Tuple[bool, dict]:
    """Verify merchant_authorization signature, expiry, and binding to the cart."""
    if not cart.merchant_authorization:
        return False, {"error": "cart has no merchant_authorization"}
    ok, claims = _verify_mandate(cart.merchant_authorization, "CartMandate", merchant_public_key)
    if not ok:
        return False, claims
    total = cart.contents.payment_request.details.total.amount
    return _bind(claims, {
        "cart_id": cart.contents.id,
        "amount": total.value,
        "currency": total.currency,
        "merchant_name": cart.contents.merchant_name,
    })


def verify_payment_authorization(
    payment: PaymentMandate, user_did: str
) -> Tuple[bool, dict]:
    """Verify user_authorization signature (against user did:key), expiry, and binding."""
    if not payment.user_authorization:
        return False, {"error": "payment has no user_authorization"}
    try:
        user_key = _resolve_did_key(user_did)
    except Exception as exc:  # noqa: BLE001
        return False, {"error": f"cannot resolve user_did '{user_did[:40]}': {exc}"}
    ok, claims = _verify_mandate(payment.user_authorization, "PaymentMandate", user_key)
    if not ok:
        return False, claims
    pmc = payment.payment_mandate_contents
    total = pmc.payment_details_total.amount
    return _bind(claims, {
        "payment_mandate_id": pmc.payment_mandate_id,
        "amount": total.value,
        "currency": total.currency,
    })
