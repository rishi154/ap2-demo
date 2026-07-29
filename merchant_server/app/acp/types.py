"""Vendored ACP types (faithful subset of the Agentic Commerce Protocol).

Source: developers.openai.com/commerce/specs (checkout + delegated payment),
docs.stripe.com/agentic-commerce/acp. Amounts are integer minor units; currency
is lowercase ISO 4217. Field names match the spec verbatim.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

Status = Literal["not_ready_for_payment", "ready_for_payment", "completed", "canceled"]


class Buyer(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone_number: Optional[str] = None


class Address(BaseModel):
    name: str
    line_one: str
    line_two: Optional[str] = None
    city: str
    state: str
    country: str
    postal_code: str
    phone_number: Optional[str] = None


class Item(BaseModel):
    id: str
    quantity: int = Field(..., gt=0)


class LineItem(BaseModel):
    id: str
    item: Item
    base_amount: int
    discount: int = 0
    subtotal: int
    tax: int = 0
    total: int


class Total(BaseModel):
    type: Literal[
        "items_base_amount", "items_discount", "subtotal",
        "discount", "fulfillment", "tax", "fee", "total",
    ]
    display_text: str
    amount: int


class PaymentProvider(BaseModel):
    provider: Literal["stripe", "adyen", "braintree"] = "stripe"
    supported_payment_methods: list[str] = Field(default_factory=lambda: ["card"])


class CheckoutSession(BaseModel):
    id: str
    buyer: Optional[Buyer] = None
    payment_provider: PaymentProvider = Field(default_factory=PaymentProvider)
    status: Status
    currency: str
    line_items: list[LineItem]
    fulfillment_address: Optional[Address] = None
    totals: list[Total]
    messages: list[dict[str, Any]] = Field(default_factory=list)
    links: list[dict[str, Any]] = Field(default_factory=list)


# --- Request bodies ---------------------------------------------------------

class CreateCheckoutRequest(BaseModel):
    items: list[Item]
    buyer: Optional[Buyer] = None
    fulfillment_address: Optional[Address] = None


class PaymentData(BaseModel):
    token: str
    provider: Literal["stripe", "adyen", "braintree"] = "stripe"
    billing_address: Optional[Address] = None


class CompleteCheckoutRequest(BaseModel):
    buyer: Optional[Buyer] = None
    payment_data: PaymentData


# --- Delegated payment / Shared Payment Token -------------------------------

class Allowance(BaseModel):
    reason: Literal["one_time", "recurring"] = "one_time"
    max_amount: int
    currency: str
    checkout_session_id: str
    merchant_id: str
    expires_at: Optional[str] = None


class DelegatePaymentRequest(BaseModel):
    payment_method: dict[str, Any]
    allowance: Allowance
    billing_address: Optional[Address] = None
    risk_signals: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SharedPaymentToken(BaseModel):
    id: str
    created: str
    allowance: Allowance
    metadata: dict[str, Any] = Field(default_factory=dict)
