"""Phase 2b: cryptographic verification of AP2 mandate authorizations, and
reconciliation with the STRICT gate (a verified AP2 authorization is equivalent
to the SD-JWT chain).
"""
import asyncio

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException

from app.config import settings
from app.routes import ucp_checkout
from app.routes.ucp_checkout import PaymentAuthorizeRequest, authorize_payment
from app.ap2_spec.builders import build_cart_mandate, build_payment_mandate
from app.ap2_spec.authorization import (
    public_key_to_did_key,
    sign_cart_authorization,
    sign_payment_authorization,
    verify_cart_authorization,
    verify_payment_authorization,
)


def _keypair():
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


# --------------------------------------------------------------------------- #
# Crypto: user_authorization on the PaymentMandate
# --------------------------------------------------------------------------- #

def test_payment_authorization_verifies_and_is_bound():
    priv, pub = _keypair()
    user_did = public_key_to_did_key(pub)
    cart = build_cart_mandate("c1", "Acme", 42.0)
    payment = build_payment_mandate("pm1", cart, payer_email="u@e.com")
    sign_payment_authorization(payment, user_did, priv)

    ok, claims = verify_payment_authorization(payment, user_did)
    assert ok
    assert claims["amount"] == 42.0 and claims["payment_mandate_id"] == "pm1"


def test_payment_authorization_rejects_wrong_signer():
    priv, pub = _keypair()
    other_priv, other_pub = _keypair()
    user_did = public_key_to_did_key(pub)
    payment = build_payment_mandate("pm2", build_cart_mandate("c2", "Acme", 10.0))
    sign_payment_authorization(payment, user_did, priv)

    ok, _ = verify_payment_authorization(payment, public_key_to_did_key(other_pub))
    assert not ok


def test_payment_authorization_rejects_amount_tamper():
    priv, pub = _keypair()
    user_did = public_key_to_did_key(pub)
    payment = build_payment_mandate("pm3", build_cart_mandate("c3", "Acme", 10.0))
    sign_payment_authorization(payment, user_did, priv)

    # Tamper the mandate amount after signing -> binding check must fail.
    payment.payment_mandate_contents.payment_details_total.amount.value = 9999.0
    ok, claims = verify_payment_authorization(payment, user_did)
    assert not ok and "not bound" in claims["error"]


# --------------------------------------------------------------------------- #
# Crypto: merchant_authorization on the CartMandate
# --------------------------------------------------------------------------- #

def test_cart_authorization_verifies_and_is_bound():
    priv, pub = _keypair()
    merchant_did = public_key_to_did_key(pub)
    cart = build_cart_mandate("c4", "Acme", 55.0)
    sign_cart_authorization(cart, merchant_did, priv)

    ok, claims = verify_cart_authorization(cart, pub)
    assert ok
    assert claims["cart_id"] == "c4" and claims["amount"] == 55.0


# --------------------------------------------------------------------------- #
# STRICT reconciliation: a verified AP2 authorization satisfies STRICT
# --------------------------------------------------------------------------- #

def test_strict_satisfied_by_ap2_authorization(monkeypatch):
    monkeypatch.setattr(settings, "STRICT_MANDATE_VERIFICATION", True)
    # Force a decline so the accepted request never reaches the live payment network.
    monkeypatch.setattr(
        ucp_checkout.fraud_engine, "calculate_fraud_score",
        lambda *a, **k: (0.99, "forced-high-for-test"),
    )
    req = PaymentAuthorizeRequest(user_id="u1", amount=10.0, ap2_authorization_verified=True)
    result = asyncio.run(authorize_payment(req))
    assert result["status"] == "declined"  # passed the STRICT gate, then declined


def test_strict_still_rejects_without_any_proof(monkeypatch):
    monkeypatch.setattr(settings, "STRICT_MANDATE_VERIFICATION", True)
    req = PaymentAuthorizeRequest(user_id="u1", amount=10.0)  # no AP2, no SD-JWT chain
    with pytest.raises(HTTPException) as exc:
        asyncio.run(authorize_payment(req))
    assert exc.value.status_code == 422
