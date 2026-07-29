"""Conformance: the /.well-known/ucp profile matches the UCP business-profile shape
(github.com/Universal-Commerce-Protocol/ucp, source/schemas/profile.json + ucp.json):
top-level {ucp, keys}, ucp.version as YYYY-MM-DD, reverse-domain capability keys, and
keys published as valid RFC 7517 JWKs with RFC 7638 thumbprint kids.
"""
import re

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.jwk_utils import public_key_to_jwk
from app.routes.ucp_profile import build_ucp_profile


def test_profile_has_ucp_and_keys_wrapper():
    profile = build_ucp_profile()
    assert set(profile.keys()) >= {"ucp", "keys"}          # spec wrapper
    assert isinstance(profile["keys"], list)               # JWK Set (not `signing_keys`)
    assert "signing_keys" not in profile


def test_ucp_object_shape():
    ucp = build_ucp_profile()["ucp"]
    assert re.match(r"^\d{4}-\d{2}-\d{2}$", ucp["version"])  # date-based version
    # capabilities + payment_handlers keyed by reverse-domain (dev.ucp.*)
    assert all(k.startswith("dev.ucp.") for k in ucp["capabilities"])
    assert all(k.startswith("dev.ucp.") for k in ucp["payment_handlers"])


def test_public_key_to_jwk_is_rfc7517_and_thumbprint_stable():
    priv = ec.generate_private_key(ec.SECP256R1())
    jwk = public_key_to_jwk(priv.public_key())
    assert jwk["kty"] == "EC" and jwk["crv"] == "P-256"
    assert jwk["x"] and jwk["y"] and jwk["alg"] == "ES256" and jwk["use"] == "sig"
    # RFC 7638 kid is deterministic for the same key.
    assert public_key_to_jwk(priv.public_key())["kid"] == jwk["kid"]


def test_profile_publishes_configured_signing_key(monkeypatch):
    priv = ec.generate_private_key(ec.SECP256R1())
    pem = priv.public_key().public_bytes(
        Encoding.PEM, PublicFormat.SubjectPublicKeyInfo
    ).decode()
    monkeypatch.setenv("UCP_SIGNING_PUBLIC_KEY_PEM", pem)

    keys = build_ucp_profile()["keys"]
    assert len(keys) == 1
    assert keys[0] == public_key_to_jwk(priv.public_key())
