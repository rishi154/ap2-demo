"""Conformance: the vendored AP2 types must not drift from the official AP2 models
(github.com/google-agentic-commerce/AP2, code/sdk/python/ap2/models). Field sets are
frozen to the spec, and a spec-shaped mandate must parse.
"""
from app.ap2_spec import (
    CartContents,
    CartMandate,
    IntentMandate,
    PaymentMandate,
    PaymentMandateContents,
    PaymentRequest,
    PaymentResponse,
)
from app.ap2_spec.payment_request import PaymentCurrencyAmount, PaymentItem

# Official AP2 field names (verbatim from the spec source).
_SPEC = {
    IntentMandate: {"user_cart_confirmation_required", "natural_language_description",
                    "merchants", "skus", "requires_refundability", "intent_expiry"},
    CartContents: {"id", "user_cart_confirmation_required", "payment_request",
                   "cart_expiry", "merchant_name"},
    CartMandate: {"contents", "merchant_authorization"},
    PaymentMandateContents: {"payment_mandate_id", "payment_details_id",
                             "payment_details_total", "payment_response",
                             "merchant_agent", "timestamp"},
    PaymentMandate: {"payment_mandate_contents", "user_authorization"},
    PaymentItem: {"label", "amount", "pending", "refund_period"},
    PaymentCurrencyAmount: {"currency", "value"},
    PaymentResponse: {"request_id", "method_name", "details", "shipping_address",
                      "shipping_option", "payer_name", "payer_email", "payer_phone"},
    PaymentRequest: {"method_data", "details", "options", "shipping_address"},
}


def test_vendored_ap2_types_match_spec_fields():
    for model, spec_fields in _SPEC.items():
        assert set(model.model_fields.keys()) == spec_fields, model.__name__


def test_spec_shaped_payment_mandate_parses():
    # Shaped exactly like an on-the-wire AP2 PaymentMandate.
    wire = {
        "payment_mandate_contents": {
            "payment_mandate_id": "pm_123",
            "payment_details_id": "pd_123",
            "payment_details_total": {"label": "Total", "amount": {"currency": "USD", "value": 42.0}},
            "payment_response": {"request_id": "pd_123", "method_name": "card",
                                 "payer_email": "u@example.com"},
            "merchant_agent": "SportZone",
            "timestamp": "2026-04-17T10:30:00Z",
        },
        "user_authorization": "eyJ...sdjwt...",
    }
    pm = PaymentMandate.model_validate(wire)
    assert pm.payment_mandate_contents.payment_details_total.amount.value == 42.0
    assert pm.user_authorization.startswith("eyJ")
