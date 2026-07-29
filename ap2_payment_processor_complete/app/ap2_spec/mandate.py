"""Vendored AP2 mandate models (faithful to ap2.models.mandate).

The three AP2 mandates — Intent, Cart, Payment — are the canonical wire objects.
They travel between agents as A2A DataParts keyed by the *_DATA_KEY constants below.
Authorization is carried as separate JWT / verifiable-presentation strings
(merchant_authorization, user_authorization), not an inline W3C proof block.
"""
from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from .payment_request import PaymentItem, PaymentRequest, PaymentResponse

# A2A DataPart keys — how each mandate is identified inside an A2A message.
CART_MANDATE_DATA_KEY = "ap2.mandates.CartMandate"
INTENT_MANDATE_DATA_KEY = "ap2.mandates.IntentMandate"
PAYMENT_MANDATE_DATA_KEY = "ap2.mandates.PaymentMandate"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


class IntentMandate(BaseModel):
    user_cart_confirmation_required: bool = True
    natural_language_description: str
    merchants: list[str] | None = None
    skus: list[str] | None = None
    requires_refundability: bool | None = False
    intent_expiry: str


class CartContents(BaseModel):
    id: str
    user_cart_confirmation_required: bool
    payment_request: PaymentRequest
    cart_expiry: str
    merchant_name: str


class CartMandate(BaseModel):
    contents: CartContents
    # base64url-encoded JWT signed by the merchant.
    merchant_authorization: str | None = None


class PaymentMandateContents(BaseModel):
    payment_mandate_id: str
    payment_details_id: str
    payment_details_total: PaymentItem
    payment_response: PaymentResponse
    merchant_agent: str
    timestamp: str = Field(default_factory=_now_iso)


class PaymentMandate(BaseModel):
    payment_mandate_contents: PaymentMandateContents
    # base64url-encoded verifiable presentation authorizing the charge.
    user_authorization: str | None = None
