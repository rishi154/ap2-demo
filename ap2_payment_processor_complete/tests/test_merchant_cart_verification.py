"""P1 follow-up: the processor resolves the merchant's verification keys from its UCP
profile (/.well-known/ucp JWKs) and verifies the merchant-signed CartMandate.
Hermetic: the profile fetch is stubbed; signatures are real ES256.
"""
from cryptography.hazmat.primitives.asymmetric import ec

from app.a2a_agent import merchant_keys
from app.a2a_agent.merchant_keys import (
    merchant_public_keys,
    resolve_merchant_keys,
    verify_merchant_signed_cart,
)
from app.ap2_spec.authorization import sign_cart_authorization
from app.ap2_spec.builders import build_cart_mandate
from app.jwk_utils import public_key_to_jwk


def _profile_with(pub):
    return {"keys": [public_key_to_jwk(pub)]}


def test_resolve_and_verify_merchant_signed_cart(monkeypatch):
    priv = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(merchant_keys, "_fetch_profile", lambda url: _profile_with(priv.public_key()))

    cart = build_cart_mandate("cs_1", "SportZone", 42.0, currency="USD")
    sign_cart_authorization(cart, "did:key:zMerchant", priv)

    keys = resolve_merchant_keys("http://merchant/.well-known/ucp")
    ok, err = verify_merchant_signed_cart(cart, keys)
    assert ok, err


def test_wrong_merchant_key_rejected(monkeypatch):
    priv = ec.generate_private_key(ec.SECP256R1())
    other = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(merchant_keys, "_fetch_profile", lambda url: _profile_with(other.public_key()))

    cart = build_cart_mandate("cs_2", "SportZone", 10.0)
    sign_cart_authorization(cart, "did:key:zMerchant", priv)

    keys = resolve_merchant_keys("http://merchant/.well-known/ucp")
    ok, _ = verify_merchant_signed_cart(cart, keys)
    assert not ok


def test_merchant_public_keys_resolves_from_profile_url(monkeypatch):
    priv = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(merchant_keys, "_fetch_profile", lambda url: _profile_with(priv.public_key()))
    keys = merchant_public_keys({"merchant_profile_url": "http://m/.well-known/ucp"})
    assert len(keys) == 1
