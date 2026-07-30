"""P1: the merchant signs the cart (merchant_authorization SD-JWT) with a real EC key.
Verifies the signature + claim binding locally; a wrong key fails.
"""
import base64
import json

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

from app.ucp.cart_signing import sign_cart_authorization


def _b64u_dec(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _verify_and_decode(sd_jwt: str, pub) -> dict:
    jwt = sd_jwt.rstrip("~").split("~")[0]
    h, p, sig = jwt.split(".")
    raw = _b64u_dec(sig)  # P1363 r||s
    der = encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    pub.verify(der, f"{h}.{p}".encode(), ec.ECDSA(hashes.SHA256()))  # raises on bad sig
    return json.loads(_b64u_dec(p))


def test_sign_cart_verifies_and_binds():
    priv = ec.generate_private_key(ec.SECP256R1())
    sd_jwt = sign_cart_authorization("cs_1", 179.98, "USD", "SportZone", "did:key:zMerchant", priv)
    payload = _verify_and_decode(sd_jwt, priv.public_key())
    assert payload["vct"] == "CartMandate"
    assert payload["cart_id"] == "cs_1"
    assert payload["amount"] == 179.98
    assert payload["currency"] == "USD"
    assert payload["merchant_name"] == "SportZone"


def test_wrong_key_fails():
    priv = ec.generate_private_key(ec.SECP256R1())
    other = ec.generate_private_key(ec.SECP256R1())
    sd_jwt = sign_cart_authorization("cs_2", 10.0, "USD", "SportZone", "did:key:zMerchant", priv)
    with pytest.raises(Exception):
        _verify_and_decode(sd_jwt, other.public_key())
