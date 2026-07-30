"""P0.2: user->agent delegation is an AP2 IntentMandate (not the bespoke
AgentAuthorizationCredential+paymentScope). The IntentMandate is trusted (self-issued),
verifies, and its fields drive scope enforcement.
"""
from cryptography.hazmat.primitives.asymmetric import ec

from app.services.scope_enforcement import ScopeEnforcement
from app.services.trust_registry import TrustRegistry
from app.services.vc_service import VCService


def _vc():
    priv = ec.generate_private_key(ec.SECP256R1())
    vc = VCService.issue_intent_mandate(
        "did:key:zUserTest", priv, "did:key:zAgentTest",
        "Buy running shoes up to $150", max_amount=150,
    )
    return vc, priv.public_key()


def test_delegation_is_ap2_intent_mandate_shape():
    vc, _ = _vc()
    assert vc["type"] == ["VerifiableCredential", "IntentMandate"]
    cs = vc["credentialSubject"]
    assert cs["id"] == "did:key:zAgentTest"
    # AP2 IntentMandate fields present
    assert cs["natural_language_description"].startswith("Buy")
    assert "intent_expiry" in cs and cs["max_amount"] == 150
    assert "user_cart_confirmation_required" in cs and "requires_refundability" in cs


def test_intent_mandate_is_trusted_self_issued_and_verifies():
    vc, pub = _vc()
    assert TrustRegistry.is_trusted_issuer("IntentMandate", "did:key:zUserTest") is True
    assert VCService.verify_credential(vc, pub, check_revocation=False, check_trust=True) is True


def test_scope_enforced_from_intent_mandate_fields():
    vc, _ = _vc()
    assert ScopeEnforcement.verify_payment_scope(vc, 100.0) == (True, None)
    ok, err = ScopeEnforcement.verify_payment_scope(vc, 200.0)
    assert ok is False and "exceeds" in err
