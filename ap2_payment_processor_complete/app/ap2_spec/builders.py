"""Convenience builders for AP2 mandates (single-line-item carts).

Used to emit AP2-compliant Cart/Payment mandates from the stack (and in tests).
For richer carts, construct the models directly.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from .mandate import CartContents, CartMandate, PaymentMandate, PaymentMandateContents
from .payment_request import (
    PaymentCurrencyAmount,
    PaymentDetailsInit,
    PaymentItem,
    PaymentMethodData,
    PaymentRequest,
    PaymentResponse,
)


def _iso_in(hours: int) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).isoformat()


def build_cart_mandate(
    cart_id: str,
    merchant_name: str,
    total_value: float,
    currency: str = "USD",
    label: str = "Cart total",
    user_cart_confirmation_required: bool = True,
    supported_method: str = "basic-card",
    merchant_authorization: str | None = None,
) -> CartMandate:
    total = PaymentItem(label=label, amount=PaymentCurrencyAmount(currency=currency, value=total_value))
    details = PaymentDetailsInit(id=f"pd_{cart_id}", display_items=[total], total=total)
    payment_request = PaymentRequest(
        method_data=[PaymentMethodData(supported_methods=supported_method)],
        details=details,
    )
    contents = CartContents(
        id=cart_id,
        user_cart_confirmation_required=user_cart_confirmation_required,
        payment_request=payment_request,
        cart_expiry=_iso_in(1),
        merchant_name=merchant_name,
    )
    return CartMandate(contents=contents, merchant_authorization=merchant_authorization)


def build_payment_mandate(
    payment_mandate_id: str,
    cart: CartMandate,
    method_name: str = "basic-card",
    payer_email: str | None = None,
    merchant_agent: str | None = None,
    user_authorization: str | None = None,
) -> PaymentMandate:
    details = cart.contents.payment_request.details
    response = PaymentResponse(
        request_id=details.id, method_name=method_name, payer_email=payer_email
    )
    contents = PaymentMandateContents(
        payment_mandate_id=payment_mandate_id,
        payment_details_id=details.id,
        payment_details_total=details.total,
        payment_response=response,
        merchant_agent=merchant_agent or cart.contents.merchant_name,
    )
    return PaymentMandate(payment_mandate_contents=contents, user_authorization=user_authorization)
