"""Conformance: the vendored ACP types must not drift from the Agentic Commerce
Protocol spec (developers.openai.com/commerce, docs.stripe.com/agentic-commerce).
Spec field names are required (subset — we vendor a faithful subset), the status
enum matches, and a spec-shaped checkout session parses.
"""
from app.acp.types import (
    Allowance,
    CheckoutSession,
    CompleteCheckoutRequest,
    LineItem,
    PaymentData,
)

# Required spec field names (subset checks: our models may omit optional fields).
_REQUIRED = {
    CheckoutSession: {"id", "status", "currency", "line_items", "totals",
                      "payment_provider", "buyer", "fulfillment_address"},
    LineItem: {"id", "item", "base_amount", "discount", "subtotal", "tax", "total"},
    PaymentData: {"token", "provider", "billing_address"},
    CompleteCheckoutRequest: {"buyer", "payment_data"},
    Allowance: {"reason", "max_amount", "currency", "checkout_session_id",
                "merchant_id", "expires_at"},
}


def test_vendored_acp_types_cover_spec_fields():
    for model, required in _REQUIRED.items():
        assert required <= set(model.model_fields.keys()), model.__name__


def test_status_enum_matches_spec():
    from typing import get_args
    status = CheckoutSession.model_fields["status"].annotation
    assert set(get_args(status)) == {
        "not_ready_for_payment", "ready_for_payment", "completed", "canceled"
    }


def test_spec_shaped_checkout_session_parses():
    wire = {
        "id": "cs_123",
        "status": "ready_for_payment",
        "currency": "usd",
        "line_items": [{
            "id": "li_1",
            "item": {"id": "prod_001", "quantity": 2},
            "base_amount": 17998, "discount": 0, "subtotal": 17998, "tax": 0, "total": 17998,
        }],
        "totals": [{"type": "total", "display_text": "Total", "amount": 17998}],
        "payment_provider": {"provider": "stripe", "supported_payment_methods": ["card"]},
    }
    session = CheckoutSession.model_validate(wire)
    assert session.status == "ready_for_payment"
    assert session.line_items[0].total == 17998
