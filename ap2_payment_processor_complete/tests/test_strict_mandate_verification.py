"""Phase 0 regression tests for STRICT_MANDATE_VERIFICATION (gap G4/G5).

These lock in the security fix: when strict mode is ON, the cryptographic mandate
chain and real signatures are mandatory — the demo_sig_ shortcut and the optional
L3a path must be refused. When strict mode is OFF, the legacy permissive demo
behavior is preserved (the strict guard is skipped).

The strict guards raise before any DB / payment-network I/O, so these tests are
hermetic. Async route handlers are driven with asyncio.run to avoid depending on
the pytest-asyncio plugin.
"""
import asyncio
import uuid
from datetime import datetime, timezone, timedelta

import pytest
from fastapi import HTTPException

from app.config import settings
from app.routes import ucp_checkout
from app.routes.ucp_checkout import authorize_payment, PaymentAuthorizeRequest
from app import mandate_service


def _run(coro):
    return asyncio.run(coro)


# --------------------------------------------------------------------------- #
# authorize_payment — the mandate chain is mandatory under strict mode
# --------------------------------------------------------------------------- #

def test_authorize_strict_requires_full_mandate_chain(monkeypatch):
    """Strict ON + no l2/l3a/l3b proofs => 422 before any fraud/network work."""
    monkeypatch.setattr(settings, "STRICT_MANDATE_VERIFICATION", True)
    req = PaymentAuthorizeRequest(user_id="u1", amount=10.0)  # no mandate proofs

    with pytest.raises(HTTPException) as exc:
        _run(authorize_payment(req))

    assert exc.value.status_code == 422
    assert "strict_mandate_verification is on" in str(exc.value.detail).lower()


def test_authorize_permissive_skips_strict_guard(monkeypatch):
    """Strict OFF => the strict guard is skipped and the request reaches fraud
    scoring (proven here by forcing a decline before any network call)."""
    monkeypatch.setattr(settings, "STRICT_MANDATE_VERIFICATION", False)
    # Force a decline so we never reach the real payment-network agent.
    monkeypatch.setattr(
        ucp_checkout.fraud_engine, "calculate_fraud_score",
        lambda *a, **k: (0.99, "forced-high-for-test"),
    )
    req = PaymentAuthorizeRequest(user_id="u1", amount=10.0)  # no mandate proofs

    result = _run(authorize_payment(req))

    # Reached fraud logic (past the strict guard) and declined — no 422 raised.
    assert result["status"] == "declined"


# --------------------------------------------------------------------------- #
# store_intent_mandate — demo_sig_ shortcut refused under strict mode
# --------------------------------------------------------------------------- #

def _demo_intent_mandate() -> dict:
    now = datetime.now(timezone.utc)
    return {
        "mandate_id": f"intent_{uuid.uuid4().hex[:8]}",
        "user_did": "did:key:z6MkExampleUser",
        "nonce": uuid.uuid4().hex,  # unique => passes replay check
        "signature": "demo_sig_abc123",
        "data": {"intent": "buy shoes", "conditions": {"max_price": 100}},
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=24)).isoformat(),
    }


def test_store_intent_strict_rejects_demo_signature(monkeypatch):
    """Strict ON + demo_sig_ signature => 401, no DB write."""
    monkeypatch.setattr(settings, "STRICT_MANDATE_VERIFICATION", True)

    with pytest.raises(HTTPException) as exc:
        mandate_service.store_intent_mandate(_demo_intent_mandate())

    assert exc.value.status_code == 401
    assert "demo_sig_" in str(exc.value.detail)
