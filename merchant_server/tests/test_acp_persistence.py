"""Phase 4: ACP checkout sessions + Shared Payment Tokens are durable across
service instances (i.e. across workers / restarts) when backed by SQLite.
"""
from fastapi import HTTPException

from app.acp.service import ACPCheckoutService
from app.acp.store import SqliteSessionStore
from app.acp.types import (
    Address,
    Allowance,
    CompleteCheckoutRequest,
    CreateCheckoutRequest,
    Item,
    PaymentData,
)

ADDR = Address(name="Jane", line_one="1 Main St", city="SF", state="CA",
               country="US", postal_code="94105")


def test_session_and_token_survive_a_new_service_instance(tmp_path):
    db = str(tmp_path / "acp.db")

    # Worker A: create a session and mint a token bound to it.
    svc_a = ACPCheckoutService(store=SqliteSessionStore(db))
    session = svc_a.create_checkout_session(
        CreateCheckoutRequest(items=[Item(id="prod_001", quantity=1)], fulfillment_address=ADDR)
    )
    total = next(t.amount for t in session.totals if t.type == "total")
    spt = svc_a.mint_shared_payment_token(
        Allowance(max_amount=total, currency="usd", checkout_session_id=session.id, merchant_id="m1")
    )

    # Worker B: a completely separate instance on the same DB sees both.
    svc_b = ACPCheckoutService(store=SqliteSessionStore(db))
    assert svc_b.get_checkout_session(session.id).status == "ready_for_payment"
    result = svc_b.complete_checkout_session(
        session.id, CompleteCheckoutRequest(payment_data=PaymentData(token=spt.id))
    )
    assert result["status"] == "completed"

    # Worker C: the completion is durable too.
    svc_c = ACPCheckoutService(store=SqliteSessionStore(db))
    assert svc_c.get_checkout_session(session.id).status == "completed"


def test_unknown_session_after_restart_is_404(tmp_path):
    svc = ACPCheckoutService(store=SqliteSessionStore(str(tmp_path / "acp.db")))
    with __import__("pytest").raises(HTTPException) as exc:
        svc.get_checkout_session("cs_nope")
    assert exc.value.status_code == 404
