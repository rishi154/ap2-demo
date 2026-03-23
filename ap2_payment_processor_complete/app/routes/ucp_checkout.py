"""UCP Checkout Sessions — core UCP REST binding"""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import uuid
from datetime import datetime, timezone

from app.fraud_detection import FraudDetectionEngine
from app.network_router import NetworkRouter
from app.mandate_validator import MandateValidator

router = APIRouter()
fraud_engine = FraudDetectionEngine(threshold=0.7)
network_router = NetworkRouter()
mandate_validator = MandateValidator()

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

def _compute_totals(line_items: List[dict]) -> dict:
    subtotal = sum(i.get("total", i["unit_price"] * i["quantity"]) for i in line_items)
    tax = round(subtotal * 0.08, 2)
    return {"subtotal": round(subtotal, 2), "tax": tax, "total": round(subtotal + tax, 2)}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _session_response(session: dict) -> dict:
    """Return session without internal fields"""
    return {k: v for k, v in session.items() if not k.startswith("_")}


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

    checkout_sessions[session_id] = session
    response = _session_response(session)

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

    # Build mandate — use AP2 extension if present, fall back to payment field
    ap2_ext = session["extensions"].get("dev.ucp.shopping.ap2_mandate", {})
    mandate = {
        "id": ap2_ext.get("cart_mandate_id") or session_id,
        "cart_mandate_id": ap2_ext.get("cart_mandate_id") or session_id,
        "modality": ap2_ext.get("modality") or req.payment.modality,
        "amount": session["totals"]["total"],
        "credential_ref": ap2_ext.get("credential_ref") or req.payment.credential_ref or "visa_token_default",
    }

    is_valid, errors = mandate_validator.validate_payment_mandate(mandate)
    if not is_valid:
        raise HTTPException(status_code=422, detail={"mandate_errors": errors})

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

    # Network routing
    _, network_response = await network_router.route_transaction(transaction, mandate)

    session["status"] = "completed"
    session["updated_at"] = _now()
    session["order"] = {
        "order_id": f"ord_{uuid.uuid4().hex[:12]}",
        "transaction_id": transaction["id"],
        "network": network_response.get("network"),
        "fraud_score": round(fraud_score, 3),
        "amount_charged": session["totals"]["total"],
        "currency": "USD",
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
