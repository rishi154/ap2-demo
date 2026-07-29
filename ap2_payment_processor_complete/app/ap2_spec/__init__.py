"""Vendored subset of the official AP2 models (github.com/google-agentic-commerce/AP2).

Faithful field-for-field copy used as the canonical AP2 wire types until the AP2 SDK
is published to PyPI, at which point this can be swapped for `from ap2.models import ...`.
"""
from .mandate import (
    CART_MANDATE_DATA_KEY,
    INTENT_MANDATE_DATA_KEY,
    PAYMENT_MANDATE_DATA_KEY,
    CartContents,
    CartMandate,
    IntentMandate,
    PaymentMandate,
    PaymentMandateContents,
)
from .payment_request import (
    ContactAddress,
    PaymentCurrencyAmount,
    PaymentDetailsInit,
    PaymentItem,
    PaymentMethodData,
    PaymentRequest,
    PaymentResponse,
)

__all__ = [
    "CART_MANDATE_DATA_KEY",
    "INTENT_MANDATE_DATA_KEY",
    "PAYMENT_MANDATE_DATA_KEY",
    "IntentMandate",
    "CartContents",
    "CartMandate",
    "PaymentMandateContents",
    "PaymentMandate",
    "PaymentCurrencyAmount",
    "PaymentItem",
    "PaymentMethodData",
    "PaymentDetailsInit",
    "PaymentRequest",
    "PaymentResponse",
    "ContactAddress",
]
