"""#3: UCP-Agent auth supports the spec `profile="url"` form (fetch the caller's
profile JWKs and verify the request signature) while keeping the legacy `did=` form.
Hermetic: the profile fetch is stubbed; signatures are real ES256/P1363.
"""
import asyncio

import base58
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import HTTPException

from app import ucp_auth
from app.ucp_auth import enforce_ucp_auth

BODY = b'{"line_items":[{"id":"prod_001"}]}'


def _sign(priv, body: bytes) -> str:
    der = priv.sign(body, ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    return (r.to_bytes(32, "big") + s.to_bytes(32, "big")).hex()


def _did_key(pub) -> str:
    pt = pub.public_bytes(Encoding.X962, PublicFormat.CompressedPoint)
    return "did:key:z" + base58.b58encode(b"\x80\x24" + pt).decode()


class _Req:
    def __init__(self, body: bytes):
        self._b = body

    async def body(self) -> bytes:
        return self._b


def test_profile_form_verifies_against_profile_jwks(monkeypatch):
    priv = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(ucp_auth, "_fetch_profile_keys",
                        lambda url: _async([priv.public_key()]))
    sig = _sign(priv, BODY)
    result = asyncio.run(enforce_ucp_auth(
        _Req(BODY), 'profile="https://agent.example/.well-known/ucp"', sig))
    assert result == "https://agent.example/.well-known/ucp"


def test_profile_form_rejects_wrong_key(monkeypatch):
    priv = ec.generate_private_key(ec.SECP256R1())
    other = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(ucp_auth, "_fetch_profile_keys",
                        lambda url: _async([other.public_key()]))
    sig = _sign(priv, BODY)  # signed by priv, but profile only has `other`
    with pytest.raises(HTTPException) as exc:
        asyncio.run(enforce_ucp_auth(_Req(BODY), 'profile="https://a/.well-known/ucp"', sig))
    assert exc.value.status_code == 401


def test_did_form_still_works_backward_compat():
    priv = ec.generate_private_key(ec.SECP256R1())
    did = _did_key(priv.public_key())
    sig = _sign(priv, BODY)
    result = asyncio.run(enforce_ucp_auth(_Req(BODY), f"did={did}", sig))
    assert result == did


def test_no_agent_is_anonymous():
    assert asyncio.run(enforce_ucp_auth(_Req(BODY), None, None)) is None


async def _async(value):
    return value
