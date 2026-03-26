"""UCP Checkout Sessions — core UCP REST binding"""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import uuid
import hmac
import hashlib
import json
from datetime import datetime, timezone

from app.fraud_detection import FraudDetectionEngine
from app.mandate_validator import MandateValidator
from app.ap2_extension import (
    AP2_EXTENSION_KEY,
    validate_ap2_chain,
    build_ap2_mandate_for_fraud,
    build_extension_summary,
)

router = APIRouter()
fraud_engine = FraudDetectionEngine(threshold=0.7)
mandate_validator = MandateValidator()

# ---------------------------------------------------------------------------
# UCP Catalog — dev.ucp.shopping.catalog.search / .lookup
# Draft spec: https://ucp.dev/draft/specification/catalog/
# Price amounts are in ISO 4217 minor units (integer cents).
# ---------------------------------------------------------------------------

def _price(amount_decimal: float, currency: str = "USD") -> dict:
    """Convert decimal dollar amount to UCP Price (minor units)."""
    return {"amount": int(round(amount_decimal * 100)), "currency": currency}


def _variant(vid: str, title: str, amount_decimal: float) -> dict:
    return {
        "id": vid,
        "title": title,
        "description": {"text": title},
        "price": _price(amount_decimal),
        "availability": {"available": True},
    }


PRODUCT_CATALOG = [
    {
        "id": "prod_001",
        "title": "White Running Shoes",
        "description": {"text": "Lightweight running shoes for all terrains"},
        "price_range": {"min": _price(89.99), "max": _price(89.99)},
        "categories": ["Footwear"],
        "variants": [_variant("prod_001_v1", "US 8", 89.99), _variant("prod_001_v2", "US 9", 89.99),
                     _variant("prod_001_v3", "US 10", 89.99), _variant("prod_001_v4", "US 11", 89.99)],
        "metadata": {"merchant": "SportZone", "emoji": "👟"},
    },
    {
        "id": "prod_002",
        "title": "Wireless Noise-Cancelling Headphones",
        "description": {"text": "Premium over-ear headphones with active noise cancellation"},
        "price_range": {"min": _price(149.99), "max": _price(149.99)},
        "categories": ["Electronics"],
        "variants": [_variant("prod_002_v1", "Black", 149.99), _variant("prod_002_v2", "White", 149.99),
                     _variant("prod_002_v3", "Silver", 149.99)],
        "metadata": {"merchant": "TechHub", "emoji": "🎧"},
    },
    {
        "id": "prod_003",
        "title": "Stainless Steel Water Bottle",
        "description": {"text": "Insulated stainless steel bottle — keeps drinks cold 24h"},
        "price_range": {"min": _price(34.99), "max": _price(34.99)},
        "categories": ["Sports"],
        "variants": [_variant("prod_003_v1", "500ml", 34.99), _variant("prod_003_v2", "750ml", 34.99),
                     _variant("prod_003_v3", "1L", 34.99)],
        "metadata": {"merchant": "EcoGear", "emoji": "🍶"},
    },
    {
        "id": "prod_004",
        "title": "Laptop Stand — Aluminium",
        "description": {"text": "Adjustable aluminium laptop stand for ergonomic desk setup"},
        "price_range": {"min": _price(59.99), "max": _price(59.99)},
        "categories": ["Accessories"],
        "variants": [_variant("prod_004_v1", "Silver", 59.99), _variant("prod_004_v2", "Space Grey", 59.99)],
        "metadata": {"merchant": "DeskPro", "emoji": "💻"},
    },
    {
        "id": "prod_005",
        "title": "Organic Cotton T-Shirt",
        "description": {"text": "100% GOTS-certified organic cotton, ethically made"},
        "price_range": {"min": _price(29.99), "max": _price(29.99)},
        "categories": ["Apparel"],
        "variants": [_variant("prod_005_v1", "XS", 29.99), _variant("prod_005_v2", "S", 29.99),
                     _variant("prod_005_v3", "M", 29.99), _variant("prod_005_v4", "L", 29.99),
                     _variant("prod_005_v5", "XL", 29.99)],
        "metadata": {"merchant": "GreenWear", "emoji": "👕"},
    },
    {
        "id": "prod_006",
        "title": "Smart Watch Fitness Tracker",
        "description": {"text": "Heart rate, GPS, sleep tracking — 7-day battery life"},
        "price_range": {"min": _price(199.99), "max": _price(199.99)},
        "categories": ["Electronics"],
        "variants": [_variant("prod_006_v1", "Black", 199.99), _variant("prod_006_v2", "Rose Gold", 199.99)],
        "metadata": {"merchant": "TechHub", "emoji": "⌚"},
    },
]

_CATALOG_INDEX = {p["id"]: p for p in PRODUCT_CATALOG}

_UCP_CATALOG_META = {"version": "2026-01-23"}


class _PriceFilter(BaseModel):
    min: Optional[int] = None  # minor units
    max: Optional[int] = None  # minor units


class _CatalogFilters(BaseModel):
    categories: Optional[List[str]] = None
    price: Optional[_PriceFilter] = None


class _CatalogPagination(BaseModel):
    limit: int = 20
    cursor: Optional[str] = None


class CatalogSearchRequest(BaseModel):
    query: Optional[str] = None
    filters: Optional[_CatalogFilters] = None
    pagination: Optional[_CatalogPagination] = None
    context: Optional[Dict[str, Any]] = None
    signals: Optional[Dict[str, Any]] = None


class CatalogLookupRequest(BaseModel):
    ids: List[str]
    context: Optional[Dict[str, Any]] = None
    signals: Optional[Dict[str, Any]] = None


@router.post("/catalog/search")
async def catalog_search(req: CatalogSearchRequest):
    """UCP Catalog capability: dev.ucp.shopping.catalog.search (draft spec)"""
    results = list(PRODUCT_CATALOG)
    pagination = req.pagination or _CatalogPagination()

    if req.query:
        q = req.query.lower()
        results = [p for p in results if q in p["title"].lower()
                   or any(q in c.lower() for c in p["categories"])]

    if req.filters:
        if req.filters.categories:
            cats = [c.lower() for c in req.filters.categories]
            results = [p for p in results if any(c.lower() in cats for c in p["categories"])]
        if req.filters.price:
            if req.filters.price.min is not None:
                results = [p for p in results if p["price_range"]["min"]["amount"] >= req.filters.price.min]
            if req.filters.price.max is not None:
                results = [p for p in results if p["price_range"]["min"]["amount"] <= req.filters.price.max]

    total = len(results)
    results = results[:pagination.limit]

    return {
        "ucp": _UCP_CATALOG_META,
        "products": results,
        "pagination": {"has_next_page": total > pagination.limit, "total_count": total},
        "messages": [],
    }


@router.post("/catalog/lookup")
async def catalog_lookup(req: CatalogLookupRequest):
    """UCP Catalog capability: dev.ucp.shopping.catalog.lookup (draft spec)"""
    products = []
    for id_ in req.ids:
        product = _CATALOG_INDEX.get(id_)
        if product:
            products.append({**product, "inputs": [{"id": id_, "match": "exact"}]})
    return {
        "ucp": _UCP_CATALOG_META,
        "products": products,
        "messages": [],
    }

# In-memory stores
checkout_sessions: Dict[str, dict] = {}
idempotency_cache: Dict[str, dict] = {}


# --------------------------------------------------------------------------- #
# Request / Response Models                                                     #
# --------------------------------------------------------------------------- #

class LineItem(BaseModel):
    id: str
    name: str
    quantity: int = 1
    unit_price: float
    total: Optional[float] = None


class BuyerInfo(BaseModel):
    user_id: str
    user_did: Optional[str] = None
    email: Optional[str] = None


class FulfillmentInfo(BaseModel):
    address: Optional[str] = None
    method: Optional[str] = "standard"


class PaymentInfo(BaseModel):
    handler: str = "ap2"
    credential_ref: Optional[str] = None
    modality: Optional[str] = "human_present"


class AP2MandateExtension(BaseModel):
    intent_mandate_id: Optional[str] = None
    cart_mandate_id: Optional[str] = None
    modality: str = "human_present"
    credential_ref: str = "visa_token_default"


class CreateCheckoutRequest(BaseModel):
    line_items: List[LineItem]
    buyer: Optional[BuyerInfo] = None
    payment: Optional[PaymentInfo] = None
    extensions: Optional[Dict[str, Any]] = None
    ap2_mode: Optional[bool] = False  # Signal AP2 activation per UCP+AP2 spec step 2


class UpdateCheckoutRequest(BaseModel):
    buyer: Optional[BuyerInfo] = None
    fulfillment: Optional[FulfillmentInfo] = None
    payment: Optional[PaymentInfo] = None
    extensions: Optional[Dict[str, Any]] = None


class CompleteCheckoutRequest(BaseModel):
    payment: PaymentInfo
    extensions: Optional[Dict[str, Any]] = None


# --------------------------------------------------------------------------- #
# Helpers                                                                       #
# --------------------------------------------------------------------------- #

_UCP_SESSION_META = {"version": "2026-01-23"}


def _compute_totals(line_items: List[dict]) -> dict:
    """Internal totals dict (decimal) — used for fraud engine and GP amount."""
    subtotal = sum(i.get("total", i["unit_price"] * i["quantity"]) for i in line_items)
    tax = round(subtotal * 0.08, 2)
    return {"subtotal": round(subtotal, 2), "tax": tax, "total": round(subtotal + tax, 2)}


def _totals_array(totals_dict: dict) -> list:
    """Convert internal totals dict to UCP spec totals array.
    Spec requires amounts in ISO 4217 minor units (integer cents).
    """
    def cents(v: float) -> int:
        return int(round(v * 100))
    return [
        {"type": "subtotal", "amount": cents(totals_dict["subtotal"]), "display_text": "Subtotal"},
        {"type": "tax",      "amount": cents(totals_dict["tax"]),      "display_text": "Tax (8%)"},
        {"type": "total",    "amount": cents(totals_dict["total"]),     "display_text": "Total"},
    ]


def _line_items_response(items: list) -> list:
    """Convert internal line items to UCP spec shape.
    Spec: { id, item: { id, title, price (cents) }, quantity, totals[] }
    """
    result = []
    for item in items:
        unit_cents = int(round(item["unit_price"] * 100))
        item_total_cents = int(round(item.get("total", item["unit_price"] * item["quantity"]) * 100))
        result.append({
            "id": item["id"],
            "item": {
                "id": item["id"],
                "title": item.get("name", item.get("title", "")),
                "price": unit_cents,
            },
            "quantity": item["quantity"],
            "totals": [{"type": "subtotal", "amount": item_total_cents, "display_text": "Item total"}],
        })
    return result


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _session_response(session: dict) -> dict:
    """Return session in UCP spec format.
    - Excludes internal (_-prefixed) fields
    - Converts totals dict → spec array (minor units)
    - Converts line_items → spec shape with item sub-object
    - Adds required spec fields: currency, ucp, links
    """
    out = {k: v for k, v in session.items() if not k.startswith("_")}
    out["currency"] = "USD"
    out["ucp"] = _UCP_SESSION_META
    out["links"] = []
    if "totals" in out and isinstance(out["totals"], dict):
        out["totals"] = _totals_array(out["totals"])
    if "line_items" in out:
        out["line_items"] = _line_items_response(session["line_items"])
    return out


def _is_ready_to_complete(session: dict) -> bool:
    """Session is ready once buyer and payment are set"""
    return bool(session.get("buyer")) and bool(session.get("payment"))


# --------------------------------------------------------------------------- #
# Endpoints                                                                     #
# --------------------------------------------------------------------------- #

@router.post("/checkout-sessions", status_code=201)
async def create_checkout(
    req: CreateCheckoutRequest,
    ucp_agent: Optional[str] = Header(None, alias="UCP-Agent"),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    request_id: Optional[str] = Header(None, alias="Request-Id"),
):
    """Create a new UCP checkout session"""

    # Idempotency — return cached response for duplicate keys
    if idempotency_key and idempotency_key in idempotency_cache:
        return idempotency_cache[idempotency_key]

    items = []
    for item in req.line_items:
        d = item.dict()
        d["total"] = round(item.unit_price * item.quantity, 2)
        items.append(d)

    session_id = f"cs_{uuid.uuid4().hex[:16]}"
    session = {
        "id": session_id,
        "status": "incomplete",
        "line_items": items,
        "totals": _compute_totals(items),
        "buyer": req.buyer.dict() if req.buyer else None,
        "fulfillment": None,
        "payment": req.payment.dict() if req.payment else None,
        "extensions": req.extensions or {},
        "ucp_agent": ucp_agent,
        "created_at": _now(),
        "updated_at": _now(),
    }

    if _is_ready_to_complete(session):
        session["status"] = "ready_for_complete"

    # AP2 mode (UCP+AP2 spec step 3): sign the checkout state so the platform
    # can bind its mandates to this exact session hash
    if req.ap2_mode:
        checkout_state = {
            "session_id": session_id,
            "totals": session["totals"],
            "line_items": items,
            "created_at": session["created_at"],
        }
        state_bytes = json.dumps(checkout_state, sort_keys=True).encode()
        sig = hmac.new(b"ap2-demo-secret", state_bytes, hashlib.sha256).hexdigest()  # noqa — hmac.new is valid
        session["_checkout_signature"] = sig
        session["ap2_mode"] = True
        session["ap2_credential_formats"] = ["sd-jwt"]

    checkout_sessions[session_id] = session
    response = _session_response(session)

    # Include checkoutSignature in response for AP2 mode
    if req.ap2_mode:
        response["checkoutSignature"] = session["_checkout_signature"]
        response["ap2_credential_formats"] = ["sd-jwt"]
        response["ap2_mode"] = True

    if idempotency_key:
        idempotency_cache[idempotency_key] = response

    return response


@router.get("/checkout-sessions/{session_id}")
async def get_checkout(session_id: str):
    """Get checkout session by ID"""
    if session_id not in checkout_sessions:
        raise HTTPException(status_code=404, detail="Checkout session not found")
    return _session_response(checkout_sessions[session_id])


@router.put("/checkout-sessions/{session_id}")
async def update_checkout(
    session_id: str,
    req: UpdateCheckoutRequest,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Update buyer, fulfillment, payment, or extensions on an incomplete session"""
    if session_id not in checkout_sessions:
        raise HTTPException(status_code=404, detail="Checkout session not found")

    session = checkout_sessions[session_id]

    if session["status"] in ("completed", "canceled"):
        raise HTTPException(status_code=409, detail=f"Cannot update a {session['status']} session")

    if req.buyer:
        session["buyer"] = req.buyer.dict()
    if req.fulfillment:
        session["fulfillment"] = req.fulfillment.dict()
    if req.payment:
        session["payment"] = req.payment.dict()
    if req.extensions:
        session["extensions"].update(req.extensions)

    session["status"] = "ready_for_complete" if _is_ready_to_complete(session) else "incomplete"
    session["updated_at"] = _now()

    return _session_response(session)


@router.post("/checkout-sessions/{session_id}/complete")
async def complete_checkout(
    session_id: str,
    req: CompleteCheckoutRequest,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    request_id: Optional[str] = Header(None, alias="Request-Id"),
):
    """Complete checkout — runs mandate validation, fraud check, and network routing"""
    if idempotency_key and idempotency_key in idempotency_cache:
        return idempotency_cache[idempotency_key]

    if session_id not in checkout_sessions:
        raise HTTPException(status_code=404, detail="Checkout session not found")

    session = checkout_sessions[session_id]

    if session["status"] == "completed":
        raise HTTPException(status_code=409, detail="Session already completed")
    if session["status"] == "canceled":
        raise HTTPException(status_code=409, detail="Session was canceled")
    if session["status"] == "incomplete":
        raise HTTPException(status_code=422, detail="Session is incomplete — set buyer and payment first")

    # Merge payment from request
    session["payment"] = req.payment.dict()
    if req.extensions:
        session["extensions"].update(req.extensions)

    # Build mandate — full AP2 chain validation if extension present,
    # otherwise fall back to basic payment mandate validation
    ap2_ext = session["extensions"].get(AP2_EXTENSION_KEY)

    if ap2_ext:
        chain_valid, chain_errors = validate_ap2_chain(ap2_ext)
        if not chain_valid:
            raise HTTPException(status_code=422, detail={"ap2_chain_errors": chain_errors})
        mandate = build_ap2_mandate_for_fraud(ap2_ext, session["totals"]["total"])
    else:
        mandate = {
            "id": session_id,
            "cart_mandate_id": session_id,
            "modality": req.payment.modality,
            "amount": session["totals"]["total"],
            "credential_ref": req.payment.credential_ref or "visa_token_default",
        }
        is_valid, errors = mandate_validator.validate_payment_mandate(mandate)
        if not is_valid:
            raise HTTPException(status_code=422, detail={"mandate_errors": errors})
        mandate["is_valid"] = True

    mandate["is_valid"] = True

    # Fraud check
    transaction = {
        "id": str(uuid.uuid4()),
        "merchant_id": session.get("merchant_id", "merchant_ucp"),
        "user_id": session["buyer"]["user_id"] if session.get("buyer") else "unknown",
        "amount": session["totals"]["total"],
        "is_new_merchant": False,
        "recent_transaction_count": 0,
    }

    fraud_score, fraud_reason = fraud_engine.calculate_fraud_score(transaction, mandate)

    if fraud_engine.should_decline(fraud_score):
        session["status"] = "canceled"
        session["updated_at"] = _now()
        session["_decline_reason"] = fraud_reason
        response = {
            **_session_response(session),
            "status": "canceled",
            "decline_reason": fraud_reason,
            "fraud_score": round(fraud_score, 3),
        }
        if idempotency_key:
            idempotency_cache[idempotency_key] = response
        return response

    # Network routing — call real Global Payments via payment_network_agent
    from app.agent.payment_network_agent import run_payment_network_agent

    first_item = session["line_items"][0] if session["line_items"] else {}
    gp_result = await run_payment_network_agent(
        transaction_id=transaction["id"],
        amount=session["totals"]["total"],
        currency="USD",
        credential_ref=mandate.get("credential_ref", "visa_token_default"),
        merchant_id=transaction["merchant_id"],
        product_name=first_item.get("name", "Product"),
        product_id=first_item.get("id", "PROD001"),
        payment_mandate_id=None,
    )

    if gp_result["status"] not in ("authorized",):
        session["status"] = "canceled"
        session["updated_at"] = _now()
        auth_result = gp_result.get("authorization_result", {})
        response = {
            **_session_response(session),
            "status": "canceled",
            "decline_reason": auth_result.get("error", "Payment declined by network"),
            "fraud_score": round(fraud_score, 3),
            "network": gp_result.get("network"),
        }
        if idempotency_key:
            idempotency_cache[idempotency_key] = response
        return response

    auth_result = gp_result["authorization_result"]
    session["status"] = "completed"
    session["updated_at"] = _now()
    session["order"] = {
        "order_id": f"ord_{uuid.uuid4().hex[:12]}",
        "transaction_id": auth_result.get("transaction_id", transaction["id"]),
        "network": gp_result.get("network"),
        "authorization_code": auth_result.get("authorization_code"),
        "processor_response": auth_result.get("processor_response"),
        "fraud_score": round(fraud_score, 3),
        "amount_charged": session["totals"]["total"],  # decimal — internal use
        "amount_charged_minor": int(round(session["totals"]["total"] * 100)),  # minor units
        "currency": "USD",
        "payment_handler": "ap2" if ap2_ext else req.payment.handler,
        "ap2_extension": build_extension_summary(ap2_ext) if ap2_ext else None,
        "completed_at": _now(),
    }

    response = _session_response(session)
    if idempotency_key:
        idempotency_cache[idempotency_key] = response

    return response


@router.post("/checkout-sessions/{session_id}/cancel")
async def cancel_checkout(session_id: str):
    """Cancel a checkout session"""
    if session_id not in checkout_sessions:
        raise HTTPException(status_code=404, detail="Checkout session not found")

    session = checkout_sessions[session_id]

    if session["status"] == "completed":
        raise HTTPException(status_code=409, detail="Cannot cancel a completed session")

    session["status"] = "canceled"
    session["updated_at"] = _now()

    return _session_response(session)


@router.get("/checkout-sessions/{session_id}/fraud-preview")
async def fraud_preview(session_id: str):
    """Return fraud scores with and without AP2 extension — for demo comparison."""
    if session_id not in checkout_sessions:
        raise HTTPException(status_code=404, detail="Checkout session not found")

    session = checkout_sessions[session_id]
    amount = session["totals"]["total"]
    user_id = session["buyer"]["user_id"] if session.get("buyer") else "unknown"

    base_txn = {
        "id": "preview",
        "merchant_id": "merchant_ucp",
        "user_id": user_id,
        "amount": amount,
        "is_new_merchant": False,
        "recent_transaction_count": 0,
    }

    # Score WITHOUT AP2
    mandate_no_ap2 = {
        "id": session_id,
        "cart_mandate_id": session_id,
        "modality": "human_not_present",
        "amount": amount,
        "credential_ref": "visa_token_default",
        "is_valid": False,
    }
    score_without, _ = fraud_engine.calculate_fraud_score(base_txn, mandate_no_ap2)

    # Score WITH AP2 (valid mandate lowers score)
    mandate_with_ap2 = {**mandate_no_ap2, "is_valid": True}
    score_with, _ = fraud_engine.calculate_fraud_score(base_txn, mandate_with_ap2)

    return {
        "session_id": session_id,
        "amount": amount,
        "fraud_score_without_ap2": round(score_without, 3),
        "fraud_score_with_ap2": round(score_with, 3),
        "reduction": round(score_without - score_with, 3),
        "threshold": fraud_engine.threshold,
        "would_decline_without_ap2": fraud_engine.should_decline(score_without),
        "would_decline_with_ap2": fraud_engine.should_decline(score_with),
    }


# --------------------------------------------------------------------------- #
# UCP+AP2 mandate creation — simplified path for UCP-initiated flows          #
# (avoids dual-signature requirement of the legacy /mandates/cart endpoint)   #
# --------------------------------------------------------------------------- #

class UCPIntentMandateRequest(BaseModel):
    user_did: str
    intent: str
    max_amount: float
    mandate_id: Optional[str] = None


class UCPCartMandateRequest(BaseModel):
    user_did: str
    merchant_id: str = "system_merchant"
    items: List[Dict[str, Any]]
    total_price: float
    intent_mandate_id: Optional[str] = None
    mandate_id: Optional[str] = None


@router.post("/mandates/intent", status_code=201)
async def create_ucp_intent_mandate(req: UCPIntentMandateRequest):
    """Create an intent mandate for a UCP+AP2 flow."""
    from app.models import IntentMandate
    from app.database import get_db_session
    from datetime import timedelta

    mandate_id = req.mandate_id or f"intent_ucp_{uuid.uuid4().hex[:12]}"
    db = get_db_session()
    try:
        m = IntentMandate(
            id=mandate_id,
            user_id=req.user_did,
            intent_text=req.intent,
            conditions=json.dumps({"max_price": req.max_amount}),
            signature=f"ucp_sig_{uuid.uuid4().hex[:16]}",
            created_at=datetime.now(timezone.utc).replace(tzinfo=None),
            expires_at=(datetime.now(timezone.utc).replace(tzinfo=None) +
                        timedelta(hours=24)),
            is_valid=True,
        )
        db.add(m)
        db.commit()
    finally:
        db.close()
    return {"mandate_id": mandate_id, "status": "created", "type": "intent"}


@router.post("/mandates/cart", status_code=201)
async def create_ucp_cart_mandate(req: UCPCartMandateRequest):
    """Create a cart mandate for a UCP+AP2 flow."""
    from app.mandate_storage import MandateStorage

    mandate_id = req.mandate_id or f"cart_ucp_{uuid.uuid4().hex[:12]}"
    MandateStorage.store_cart_mandate(
        mandate_id=mandate_id,
        user_did=req.user_did,
        merchant_id=req.merchant_id,
        items=req.items,
        total_price=req.total_price,
        agent_signature=f"ucp_sig_{uuid.uuid4().hex[:16]}",
        intent_mandate_id=req.intent_mandate_id,
    )
    return {"mandate_id": mandate_id, "status": "created", "type": "cart"}


class AP2MandateAttachment(BaseModel):
    intent_mandate_id: Optional[str] = None
    cart_mandate_id: str
    modality: str = "human_present"
    credential_ref: str = "visa_token_default"


@router.put("/checkout-sessions/{session_id}/ap2-mandate")
async def attach_ap2_mandate(session_id: str, req: AP2MandateAttachment):
    """Attach and validate AP2 mandate chain to a checkout session.

    Validates the full Intent → Cart → Payment chain against the database
    and stores it as the dev.ucp.shopping.ap2_mandate extension block.
    """
    if session_id not in checkout_sessions:
        raise HTTPException(status_code=404, detail="Checkout session not found")

    session = checkout_sessions[session_id]

    if session["status"] in ("completed", "canceled"):
        raise HTTPException(status_code=409, detail=f"Cannot modify a {session['status']} session")

    extension = {
        "intent_mandate_id": req.intent_mandate_id,
        "cart_mandate_id": req.cart_mandate_id,
        "modality": req.modality,
        "credential_ref": req.credential_ref,
    }

    is_valid, errors = validate_ap2_chain(extension)
    if not is_valid:
        raise HTTPException(status_code=422, detail={"ap2_chain_errors": errors})

    session["extensions"][AP2_EXTENSION_KEY] = {
        **extension,
        "chain_validated_at": _now(),
    }
    session["status"] = "ready_for_complete" if _is_ready_to_complete(session) else "incomplete"
    session["updated_at"] = _now()

    return {
        **_session_response(session),
        "ap2_extension_summary": build_extension_summary(extension),
    }
