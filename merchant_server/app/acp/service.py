"""In-memory ACP checkout service, priced from the merchant catalog.

Lifecycle: create -> (ready_for_payment) -> complete (with a Shared Payment Token).
On completion it validates the SPT's allowance, maps to a processor authorization,
and can emit an AP2 CartMandate DataPart so the payment flows onto the AP2 rail.

State is in-memory (POC); swap for a store in Phase 4.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException

from app.routes.catalog import PRODUCT_CATALOG

from .store import InMemorySessionStore, SessionStore
from .types import (
    Allowance,
    CheckoutSession,
    CompleteCheckoutRequest,
    CreateCheckoutRequest,
    Item,
    LineItem,
    SharedPaymentToken,
    Total,
)

# AP2 A2A DataPart key (stable protocol constant; avoids importing the processor's ap2_spec).
AP2_CART_MANDATE_DATA_KEY = "ap2.mandates.CartMandate"
_MERCHANT_ID = "merchant_ucp"
_MERCHANT_NAME = "SportZone"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _price_index() -> dict[str, tuple[int, str]]:
    """id -> (unit_amount_minor, title) for products and their variants."""
    index: dict[str, tuple[int, str]] = {}
    for p in PRODUCT_CATALOG:
        index[p["id"]] = (p["price_range"]["min"]["amount"], p["title"])
        for v in p.get("variants", []):
            index[v["id"]] = (v["price"]["amount"], v["title"])
    return index


class ACPCheckoutService:
    def __init__(self, store: SessionStore | None = None) -> None:
        # Default in-memory; pass SqliteSessionStore for durability across workers/restart.
        self.store: SessionStore = store or InMemorySessionStore()

    # -- create / get -------------------------------------------------------

    def create_checkout_session(self, req: CreateCheckoutRequest) -> CheckoutSession:
        index = _price_index()
        line_items: list[LineItem] = []
        subtotal = 0
        for item in req.items:
            if item.id not in index:
                raise HTTPException(404, f"unknown item '{item.id}'")
            unit, _title = index[item.id]
            amount = unit * item.quantity
            subtotal += amount
            line_items.append(
                LineItem(
                    id=f"li_{uuid.uuid4().hex[:8]}",
                    item=item,
                    base_amount=amount,
                    subtotal=amount,
                    total=amount,
                )
            )
        total = subtotal  # tax/shipping = 0 in this POC
        session = CheckoutSession(
            id=f"cs_{uuid.uuid4().hex[:12]}",
            buyer=req.buyer,
            status=("ready_for_payment" if req.fulfillment_address else "not_ready_for_payment"),
            currency="usd",
            line_items=line_items,
            fulfillment_address=req.fulfillment_address,
            totals=[
                Total(type="subtotal", display_text="Subtotal", amount=subtotal),
                Total(type="total", display_text="Total", amount=total),
            ],
        )
        self.store.save_session(session)
        return session

    def get_checkout_session(self, session_id: str) -> CheckoutSession:
        session = self.store.get_session(session_id)
        if session is None:
            raise HTTPException(404, f"unknown checkout session '{session_id}'")
        return session

    # -- delegated payment token (PSP role; here for a self-contained demo) --

    def mint_shared_payment_token(self, allowance: Allowance) -> SharedPaymentToken:
        spt = SharedPaymentToken(id=f"vt_{uuid.uuid4().hex}", created=_now(), allowance=allowance)
        self.store.save_token(spt)
        return spt

    # -- complete -----------------------------------------------------------

    def _session_total(self, session: CheckoutSession) -> int:
        return next(t.amount for t in session.totals if t.type == "total")

    def complete_checkout_session(
        self, session_id: str, req: CompleteCheckoutRequest
    ) -> dict:
        session = self.get_checkout_session(session_id)
        if session.status != "ready_for_payment":
            raise HTTPException(409, f"session not ready_for_payment (status={session.status})")

        total = self._session_total(session)
        token_id = req.payment_data.token
        spt = self.store.get_token(token_id)
        if spt is not None:
            # Enforce the Shared Payment Token allowance.
            if spt.allowance.checkout_session_id != session_id:
                raise HTTPException(402, "shared payment token not bound to this checkout session")
            if spt.allowance.max_amount < total:
                raise HTTPException(402, "shared payment token allowance is less than the total")

        session.status = "completed"
        self.store.save_session(session)  # persist the status transition
        buyer_email = (req.buyer or session.buyer or None) and (
            (req.buyer.email if req.buyer else None) or (session.buyer.email if session.buyer else None)
        )
        # Map to the processor's authorization (amounts in major units / dollars).
        authorization = {
            "user_id": buyer_email or "acp_buyer",
            "amount": round(total / 100, 2),
            "currency": session.currency.upper(),
            "merchant_id": _MERCHANT_ID,
            "credential_ref": token_id,  # the Shared Payment Token
            "modality": "human_not_present",
        }
        return {
            "id": f"order_{uuid.uuid4().hex[:12]}",
            "checkout_session_id": session_id,
            "status": "completed",
            "total": total,
            "currency": session.currency,
            "authorization": authorization,
            "ap2_cart_mandate": self.session_to_ap2_cart_mandate(session),
        }

    # -- ACP -> AP2 bridge --------------------------------------------------

    def session_to_ap2_cart_mandate(self, session: CheckoutSession) -> dict:
        """Emit an AP2 CartMandate DataPart dict for this session (amounts in dollars)."""
        total_major = round(self._session_total(session) / 100, 2)
        display_items = [
            {
                "label": li.item.id,
                "amount": {"currency": session.currency.upper(), "value": round(li.total / 100, 2)},
            }
            for li in session.line_items
        ]
        total_item = {
            "label": "Total",
            "amount": {"currency": session.currency.upper(), "value": total_major},
        }
        cart_mandate = {
            "contents": {
                "id": session.id,
                "user_cart_confirmation_required": True,
                "payment_request": {
                    "method_data": [{"supported_methods": "card"}],
                    "details": {
                        "id": f"pd_{session.id}",
                        "display_items": display_items,
                        "total": total_item,
                    },
                },
                "cart_expiry": _now(),
                "merchant_name": _MERCHANT_NAME,
            }
        }

        # P1: the merchant cryptographically attests the cart (merchant_authorization),
        # which the processor verifies. Unsigned in dev if no merchant key is configured.
        from app.ucp.cart_signing import merchant_signing_config, sign_cart_authorization

        merchant_did, merchant_priv = merchant_signing_config()
        if merchant_did and merchant_priv:
            cart_mandate["merchant_authorization"] = sign_cart_authorization(
                cart_id=session.id, amount=total_major, currency=session.currency.upper(),
                merchant_name=_MERCHANT_NAME, merchant_did=merchant_did,
                merchant_private_key=merchant_priv,
            )

        return {AP2_CART_MANDATE_DATA_KEY: cart_mandate}
