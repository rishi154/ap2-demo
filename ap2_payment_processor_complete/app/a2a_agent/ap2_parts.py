"""Carry AP2 mandates over A2A as DataParts, and adapt them to the processor.

AP2's A2A binding puts each mandate in a message DataPart keyed by its *_DATA_KEY
(e.g. {"ap2.mandates.PaymentMandate": {...}}). These helpers build such parts,
extract/parse them back into the vendored AP2 models, and adapt an AP2 mandate to
the processor's existing PaymentAuthorizeRequest.
"""
from __future__ import annotations

from typing import Iterable

from a2a.helpers import new_data_part
from a2a.types import Part

from app.ap2_spec import (
    CART_MANDATE_DATA_KEY,
    INTENT_MANDATE_DATA_KEY,
    PAYMENT_MANDATE_DATA_KEY,
    CartMandate,
    IntentMandate,
    PaymentMandate,
)

_KEY_BY_TYPE = {
    IntentMandate: INTENT_MANDATE_DATA_KEY,
    CartMandate: CART_MANDATE_DATA_KEY,
    PaymentMandate: PAYMENT_MANDATE_DATA_KEY,
}


# --------------------------------------------------------------------------- #
# Build
# --------------------------------------------------------------------------- #

def mandate_to_data_part(mandate: IntentMandate | CartMandate | PaymentMandate) -> Part:
    """Wrap one AP2 mandate as an A2A DataPart keyed by its AP2 data key."""
    key = _KEY_BY_TYPE[type(mandate)]
    return new_data_part({key: mandate.model_dump(mode="json", exclude_none=True)})


def mandate_parts(*mandates) -> list[Part]:
    return [mandate_to_data_part(m) for m in mandates]


# --------------------------------------------------------------------------- #
# Extract / parse
# --------------------------------------------------------------------------- #

def merge_data_parts(payload: dict, data_parts: Iterable[dict]) -> dict:
    """Merge A2A DataPart dicts (from get_data_parts) into an op payload."""
    for d in data_parts:
        if isinstance(d, dict):
            payload.update(d)
    return payload


def extract_mandates(payload: dict) -> dict:
    """Pull parsed AP2 mandates out of a merged payload, keyed by short name."""
    out: dict[str, object] = {}
    if INTENT_MANDATE_DATA_KEY in payload:
        out["intent"] = IntentMandate.model_validate(payload[INTENT_MANDATE_DATA_KEY])
    if CART_MANDATE_DATA_KEY in payload:
        out["cart"] = CartMandate.model_validate(payload[CART_MANDATE_DATA_KEY])
    if PAYMENT_MANDATE_DATA_KEY in payload:
        out["payment"] = PaymentMandate.model_validate(payload[PAYMENT_MANDATE_DATA_KEY])
    return out


# --------------------------------------------------------------------------- #
# Adapt AP2 -> processor
# --------------------------------------------------------------------------- #

def ap2_to_authorize_kwargs(
    payment: PaymentMandate,
    cart: CartMandate | None = None,
    intent: IntentMandate | None = None,
) -> dict:
    """Map an AP2 PaymentMandate (+ optional cart/intent) to PaymentAuthorizeRequest kwargs."""
    pmc = payment.payment_mandate_contents
    total = pmc.payment_details_total.amount
    pr = pmc.payment_response

    confirmation_required = True
    if cart is not None:
        confirmation_required = cart.contents.user_cart_confirmation_required
    elif intent is not None:
        confirmation_required = intent.user_cart_confirmation_required

    return {
        "user_id": pr.payer_email or "ap2_user",
        "user_did": None,
        "amount": total.value,
        "currency": total.currency,
        "merchant_id": (cart.contents.merchant_name if cart else pmc.merchant_agent),
        "product_name": pmc.payment_details_total.label,
        "credential_ref": pr.method_name,
        "modality": "human_present" if confirmation_required else "human_not_present",
        "ap2_mandate": {
            "cart_mandate_id": (cart.contents.id if cart else None),
            "modality": "human_present" if confirmation_required else "human_not_present",
            "credential_ref": pr.method_name,
        },
    }
