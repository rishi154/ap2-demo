"""Vendored AP2 payment-request models (faithful subset of ap2.models.payment_request).

Source: github.com/google-agentic-commerce/AP2 (code/sdk/python/ap2/models). Vendored
verbatim (field names/types/defaults) because the AP2 SDK is git-only, not on PyPI.
Mirrors the W3C Payment Request API shapes that AP2 CartMandate/PaymentMandate reference.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ContactAddress(BaseModel):
    """Permissive W3C ContactAddress (extra fields allowed)."""

    model_config = ConfigDict(extra="allow")

    recipient: str | None = None
    organization: str | None = None
    address_line: list[str] | None = None
    city: str | None = None
    region: str | None = None
    country: str | None = None
    postal_code: str | None = None
    phone: str | None = None


class PaymentCurrencyAmount(BaseModel):
    currency: str = Field(..., description="The three-letter ISO 4217 currency code.")
    value: float = Field(..., description="The monetary value.")


class PaymentItem(BaseModel):
    label: str
    amount: PaymentCurrencyAmount
    pending: bool | None = None
    refund_period: int = 30


class PaymentShippingOption(BaseModel):
    id: str
    label: str
    amount: PaymentCurrencyAmount
    selected: bool | None = False


class PaymentOptions(BaseModel):
    request_payer_name: bool | None = False
    request_payer_email: bool | None = False
    request_payer_phone: bool | None = False
    request_shipping: bool | None = True
    shipping_type: str | None = None


class PaymentMethodData(BaseModel):
    supported_methods: str
    data: dict[str, Any] | None = Field(default_factory=dict)


class PaymentDetailsModifier(BaseModel):
    supported_methods: str
    total: PaymentItem | None = None
    additional_display_items: list[PaymentItem] | None = None
    data: dict[str, Any] | None = None


class PaymentDetailsInit(BaseModel):
    id: str
    display_items: list[PaymentItem]
    shipping_options: list[PaymentShippingOption] | None = None
    modifiers: list[PaymentDetailsModifier] | None = None
    total: PaymentItem


class PaymentRequest(BaseModel):
    method_data: list[PaymentMethodData]
    details: PaymentDetailsInit
    options: PaymentOptions | None = None
    shipping_address: ContactAddress | None = None


class PaymentResponse(BaseModel):
    request_id: str
    method_name: str
    details: dict[str, Any] | None = None
    shipping_address: ContactAddress | None = None
    shipping_option: PaymentShippingOption | None = None
    payer_name: str | None = None
    payer_email: str | None = None
    payer_phone: str | None = None
