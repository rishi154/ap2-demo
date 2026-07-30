"""P1 follow-up — resolve the merchant's verification keys from its UCP profile and
verify a merchant-signed CartMandate.

The merchant signs the cart (merchant_authorization) with its EC key and publishes the
matching public key in its /.well-known/ucp `keys` JWK Set. The processor fetches that
profile, converts the JWKs to public keys, and verifies the cart signature — no
out-of-band key exchange. `_fetch_profile` is separated so tests can stub the network.
"""
from __future__ import annotations

import os

import httpx

from app.jwk_utils import jwk_to_public_key
from app.ap2_spec import CartMandate
from app.ap2_spec.authorization import verify_cart_authorization


def _fetch_profile(profile_url: str) -> dict:
    resp = httpx.get(profile_url, timeout=5)
    resp.raise_for_status()
    return resp.json()


def resolve_merchant_keys(profile_url: str) -> list:
    """Return the merchant's EC public keys from its UCP profile `keys` JWK Set."""
    keys = []
    for jwk in _fetch_profile(profile_url).get("keys", []):
        try:
            keys.append(jwk_to_public_key(jwk))
        except Exception:  # noqa: BLE001
            continue
    return keys


def merchant_public_keys(payload: dict) -> list:
    """Resolve merchant verification keys from an explicit PEM, a profile URL, or env."""
    if payload.get("merchant_public_key"):
        from app.crypto_utils import KeyManager
        return [KeyManager.load_public_key(payload["merchant_public_key"])]
    url = payload.get("merchant_profile_url") or os.getenv("MERCHANT_UCP_URL")
    return resolve_merchant_keys(url) if url else []


def verify_merchant_signed_cart(cart: CartMandate, keys: list) -> tuple[bool, str]:
    """Verify cart.merchant_authorization against any of the merchant's keys."""
    if not cart.merchant_authorization:
        return False, "cart has no merchant_authorization"
    if not keys:
        return False, "no merchant verification keys available"
    for key in keys:
        ok, _ = verify_cart_authorization(cart, key)
        if ok:
            return True, ""
    return False, "merchant_authorization did not verify against any merchant key"
