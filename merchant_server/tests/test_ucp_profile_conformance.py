"""Conformance: the merchant /.well-known/ucp profile matches the UCP business-profile
shape ({ucp, keys}, date-based version, reverse-domain capability keys) and publishes
RFC 7517 JWKs. Also checks the a2a service advertises the real Agent Card (not the
retired :9000 bus).
"""
import re

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.jwk_utils import public_key_to_jwk
from app.routes.profile import build_merchant_profile


def test_profile_has_ucp_and_keys_wrapper():
    profile = build_merchant_profile()
    assert set(profile.keys()) >= {"ucp", "keys"}
    assert isinstance(profile["keys"], list)
    assert "signing_keys" not in profile


def test_ucp_object_declares_real_capabilities():
    ucp = build_merchant_profile()["ucp"]
    assert re.match(r"^\d{4}-\d{2}-\d{2}$", ucp["version"])
    caps = ucp["capabilities"]
    assert all(k.startswith("dev.ucp.") for k in caps)
    # The merchant owns checkout + catalog; declare exactly those (not fabricated ones).
    assert "dev.ucp.shopping.checkout" in caps
    assert "dev.ucp.shopping.catalog.search" in caps


def test_a2a_service_points_at_the_real_agent_card():
    services = build_merchant_profile()["ucp"]["services"]
    # Must advertise the a2a-sdk Agent Card, not the retired :9000 DIDComm bus.
    assert services["a2a"]["agent_card"].endswith("/.well-known/agent-card.json")
    assert ":9000" not in services["a2a"]["agent_card"]


def test_profile_publishes_configured_signing_key(monkeypatch):
    priv = ec.generate_private_key(ec.SECP256R1())
    pem = priv.public_key().public_bytes(
        Encoding.PEM, PublicFormat.SubjectPublicKeyInfo
    ).decode()
    monkeypatch.setenv("MERCHANT_UCP_SIGNING_PUBLIC_KEY_PEM", pem)

    keys = build_merchant_profile()["keys"]
    assert len(keys) == 1
    assert keys[0] == public_key_to_jwk(priv.public_key())
