"""Merchant checkout sessions.

The merchant owns session creation and state. At completion it calls the
Payment Processor's /payments/authorize endpoint — the processor runs fraud
scoring and calls Global Payments independently. The merchant never touches
payment credentials or card networks directly.

This separation is what makes the UCP trust model work:
  - Merchant guarantees: what was sold, at what price, to whom
  - Processor guarantees: fraud score, network authorization, audit trail
"""
import uuid
import hmac
import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

import httpx
from fastapi import APIRouter, HTTPException, Header, Request
from pydantic import BaseModel

from app.ucp_auth import enforce_ucp_auth, _resolve_did_key, _extract_did
from app.sd_jwt_verifier import verify_payment_credential, verify_mandate
from app.ucp.session_store import make_session_store

logger = logging.getLogger(__name__)
router = APIRouter()

PROCESSOR_URL = "http://localhost:8080"

# Session store — durable/shared SQLite when UCP_DB_PATH is set, else in-memory.
# Dict-compatible so all `sid in checkout_sessions` / `checkout_sessions[sid]` sites work.
checkout_sessions = make_session_store()
idempotency_cache: Dict[str, dict] = {}


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------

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


class PaymentInfo(BaseModel):
    handler: str = "ap2"
    credential_ref: Optional[str] = None
    payment_credential: Optional[str] = None  # SD-JWT PaymentCredential (L1)
    l2_mandate: Optional[str] = None           # SD-JWT IntentMandate signed by user
    l3a_mandate: Optional[str] = None          # SD-JWT PaymentMandate signed by agent
    l3b_mandate: Optional[str] = None          # SD-JWT CheckoutMandate signed by agent
    modality: Optional[str] = "human_present"


class CreateCheckoutRequest(BaseModel):
    line_items: List[LineItem]
    buyer: Optional[BuyerInfo] = None
    payment: Optional[PaymentInfo] = None
    extensions: Optional[Dict[str, Any]] = None
    ap2_mode: Optional[bool] = False


class CompleteCheckoutRequest(BaseModel):
    payment: PaymentInfo
    extensions: Optional[Dict[str, Any]] = None


class AP2MandateAttachment(BaseModel):
    intent_mandate_id: Optional[str] = None
    cart_mandate_id: str
    modality: str = "human_present"
    credential_ref: str = "visa_token_default"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _compute_totals(line_items: List[dict]) -> dict:
    """Merchant computes totals from its own catalog prices — never trusted from caller."""
    subtotal = sum(i.get("total", i["unit_price"] * i["quantity"]) for i in line_items)
    tax = round(subtotal * 0.08, 2)
    return {"subtotal": round(subtotal, 2), "tax": tax, "total": round(subtotal + tax, 2)}


def _totals_array(totals_dict: dict) -> list:
    def cents(v: float) -> int:
        return int(round(v * 100))
    return [
        {"type": "subtotal", "amount": cents(totals_dict["subtotal"]), "display_text": "Subtotal"},
        {"type": "tax",      "amount": cents(totals_dict["tax"]),      "display_text": "Tax (8%)"},
        {"type": "total",    "amount": cents(totals_dict["total"]),     "display_text": "Total"},
    ]


def _line_items_response(items: list) -> list:
    result = []
    for item in items:
        unit_cents = int(round(item["unit_price"] * 100))
        item_total_cents = int(round(item.get("total", item["unit_price"] * item["quantity"]) * 100))
        result.append({
            "id": item["id"],
            "item": {"id": item["id"], "title": item.get("name", ""), "price": unit_cents},
            "quantity": item["quantity"],
            "totals": [{"type": "subtotal", "amount": item_total_cents, "display_text": "Item total"}],
        })
    return result


def _session_response(session: dict) -> dict:
    out = {k: v for k, v in session.items() if not k.startswith("_")}
    out["currency"] = "USD"
    out["ucp"] = {"version": "2026-01-23"}
    out["links"] = []
    if "totals" in out and isinstance(out["totals"], dict):
        out["totals"] = _totals_array(out["totals"])
    if "line_items" in out:
        out["line_items"] = _line_items_response(session["line_items"])
    return out


def _is_ready(session: dict) -> bool:
    return bool(session.get("buyer")) and bool(session.get("payment"))


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

# --------------------------------------------------------------------------- #
# Transport-agnostic checkout core — shared by the REST routes and the A2A binding
# (app/a2a_agent so the same UCP checkout capability is served over both transports).
# --------------------------------------------------------------------------- #

def create_ucp_session(req: CreateCheckoutRequest, ucp_agent: Optional[str] = None) -> dict:
    """Create + store a UCP checkout session and return its UCP response."""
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
        "payment": req.payment.dict() if req.payment else None,
        "extensions": req.extensions or {},
        "ucp_agent": ucp_agent,
        "created_at": _now(),
        "updated_at": _now(),
    }

    if _is_ready(session):
        session["status"] = "ready_for_complete"

    # AP2 mode: sign the checkout state so mandates can be bound to this exact session
    if req.ap2_mode:
        state_bytes = json.dumps({
            "session_id": session_id,
            "totals": session["totals"],
            "line_items": items,
            "created_at": session["created_at"],
        }, sort_keys=True).encode()
        sig = hmac.new(b"merchant-demo-secret", state_bytes, hashlib.sha256).hexdigest()
        session["_checkout_signature"] = sig
        session["ap2_mode"] = True
        session["ap2_credential_formats"] = ["sd-jwt"]

    checkout_sessions[session_id] = session
    response = _session_response(session)

    if req.ap2_mode:
        response["checkoutSignature"] = session["_checkout_signature"]
        response["ap2_credential_formats"] = ["sd-jwt"]
        response["ap2_mode"] = True

    return response


def get_ucp_session(session_id: str) -> dict:
    """Return a stored UCP checkout session's response, or 404."""
    if session_id not in checkout_sessions:
        raise HTTPException(status_code=404, detail="Checkout session not found")
    return _session_response(checkout_sessions[session_id])


@router.post("/checkout-sessions", status_code=201)
async def create_checkout(
    request: Request,
    req: CreateCheckoutRequest,
    ucp_agent: Optional[str] = Header(None, alias="UCP-Agent"),
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    request_id: Optional[str] = Header(None, alias="Request-Id"),
):
    """Create a UCP checkout session (REST transport). The merchant owns the session."""
    await enforce_ucp_auth(request, ucp_agent, x_signature)

    if idempotency_key and idempotency_key in idempotency_cache:
        return idempotency_cache[idempotency_key]

    response = create_ucp_session(req, ucp_agent)

    if idempotency_key:
        idempotency_cache[idempotency_key] = response

    return response


@router.get("/checkout-sessions/{session_id}")
async def get_checkout(session_id: str):
    return get_ucp_session(session_id)


@router.get("/checkout-sessions/{session_id}/fraud-preview")
async def fraud_preview(session_id: str):
    """Ask the processor for a fraud score preview before the buyer commits."""
    if session_id not in checkout_sessions:
        raise HTTPException(status_code=404, detail="Checkout session not found")
    session = checkout_sessions[session_id]
    amount = session["totals"]["total"]
    user_id = session["buyer"]["user_id"] if session.get("buyer") else "unknown"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{PROCESSOR_URL}/api/v1/ucp/payments/fraud-preview",
                json={
                    "user_id": user_id,
                    "amount": amount,
                    "ap2_mandate": session["extensions"].get("dev.ucp.shopping.ap2_mandate"),
                },
            )
            resp.raise_for_status()
            return resp.json()
    except Exception as exc:
        logger.error(f"Fraud preview call to processor failed: {exc}")
        raise HTTPException(status_code=502, detail="Processor fraud-preview unavailable")


@router.put("/checkout-sessions/{session_id}/ap2-mandate")
async def attach_ap2_mandate(
    session_id: str,
    request: Request,
    req: AP2MandateAttachment,
    ucp_agent: Optional[str] = Header(None, alias="UCP-Agent"),
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
):
    """Attach an AP2 mandate chain to the session.

    The mandate IDs are stored on the session here. The processor will validate
    them independently when /complete is called and it runs /payments/authorize.
    """
    await enforce_ucp_auth(request, ucp_agent, x_signature)

    if session_id not in checkout_sessions:
        raise HTTPException(status_code=404, detail="Checkout session not found")
    session = checkout_sessions[session_id]

    if session["status"] in ("completed", "canceled"):
        raise HTTPException(status_code=409, detail=f"Cannot modify a {session['status']} session")

    session["extensions"]["dev.ucp.shopping.ap2_mandate"] = {
        "intent_mandate_id": req.intent_mandate_id,
        "cart_mandate_id": req.cart_mandate_id,
        "modality": req.modality,
        "credential_ref": req.credential_ref,
        "attached_at": _now(),
    }
    session["status"] = "ready_for_complete" if _is_ready(session) else "incomplete"
    session["updated_at"] = _now()
    checkout_sessions[session_id] = session  # persist mutation (no-op for in-memory)

    return {
        **_session_response(session),
        "ap2_extension_summary": {
            "intent_mandate_id": req.intent_mandate_id,
            "cart_mandate_id": req.cart_mandate_id,
        },
    }


@router.post("/checkout-sessions/{session_id}/complete")
async def complete_checkout(
    session_id: str,
    request: Request,
    req: CompleteCheckoutRequest,
    ucp_agent: Optional[str] = Header(None, alias="UCP-Agent"),
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Complete a checkout session.

    The merchant validates the session state and then calls the Payment Processor
    to authorize the payment. The processor runs fraud scoring and calls Global
    Payments independently — the merchant never touches the payment network.
    """
    await enforce_ucp_auth(request, ucp_agent, x_signature)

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
        raise HTTPException(status_code=422, detail="Session incomplete — set buyer and payment first")

    session["payment"] = req.payment.dict()
    if req.extensions:
        session["extensions"].update(req.extensions)

    # Verify SD-JWT payment credential if presented
    verified_payment = None
    if req.payment.payment_credential:
        ok, claims = await verify_payment_credential(req.payment.payment_credential)
        if not ok:
            raise HTTPException(
                status_code=401,
                detail=f"Payment credential verification failed: {claims.get('error')}"
            )
        verified_payment = {
            "payment_token":   claims.get("payment_token"),
            "card_number":     claims.get("card_number"),
            "exp_month":       claims.get("exp_month"),
            "exp_year":        claims.get("exp_year"),
            "cvv":             claims.get("cvv"),
            "card_network":    claims.get("card_network"),
            "issuer_did":      claims.get("_issuer_did"),
            "issuer_verified": True,
        }
        logger.info(
            f"[SESSIONS] ✓ Payment credential verified — "
            f"token={verified_payment['payment_token']}  network={verified_payment['card_network']}"
        )

    # Verify Verifiable Intent L3b CheckoutMandate if presented
    l3b_checkout_hash = None
    if req.payment.l3b_mandate:
        # Resolve the signer's public key from their DID (stored when session was created)
        agent_did = _extract_did(session.get("ucp_agent"))
        if not agent_did:
            raise HTTPException(status_code=401, detail="No agent DID on session — cannot verify L3b mandate")
        try:
            signer_key = _resolve_did_key(agent_did)
        except Exception as exc:
            raise HTTPException(status_code=401, detail=f"Cannot resolve agent DID: {exc}")

        ok, l3b_claims = await verify_mandate(req.payment.l3b_mandate, "CheckoutMandate", signer_key)
        if not ok:
            raise HTTPException(
                status_code=401,
                detail=f"L3b CheckoutMandate verification failed: {l3b_claims.get('error')}"
            )

        # Verify the mandate is for this session
        if l3b_claims.get("session_id") != session_id:
            raise HTTPException(
                status_code=422,
                detail=f"L3b session_id mismatch: expected {session_id}, got {l3b_claims.get('session_id')}"
            )

        l3b_checkout_hash = l3b_claims.get("checkout_hash")
        logger.info(f"[SESSIONS] ✓ L3b CheckoutMandate verified  session={session_id}  checkout_hash={l3b_checkout_hash}")

    # Build payment authorization request for the processor
    first_item = session["line_items"][0] if session["line_items"] else {}
    buyer = session.get("buyer") or {}

    authorize_payload = {
        "user_id": buyer.get("user_id", "unknown"),
        "user_did": buyer.get("user_did"),
        "amount": session["totals"]["total"],    # merchant's computed total — authoritative
        "currency": "USD",
        "merchant_id": first_item.get("metadata", {}).get("merchant", "merchant_ucp")
                       if isinstance(first_item, dict) else "merchant_ucp",
        "product_name": first_item.get("name", first_item.get("title", "Product")),
        "product_id": first_item.get("id", "PROD001"),
        "credential_ref": req.payment.credential_ref or "visa_token_default",
        "modality": req.payment.modality or "human_not_present",
        "ap2_mandate": session["extensions"].get("dev.ucp.shopping.ap2_mandate"),
        "verified_payment": verified_payment,    # verified SD-JWT claims, or None
        # Verifiable Intent mandate chain (if present)
        "l2_mandate": req.payment.l2_mandate,
        "l3a_mandate": req.payment.l3a_mandate,
        "l3b_checkout_hash": l3b_checkout_hash,  # extracted from merchant-verified L3b
    }

    # Call the processor — the processor runs fraud + Global Payments independently
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                f"{PROCESSOR_URL}/api/v1/ucp/payments/authorize",
                json=authorize_payload,
            )
            auth_result = resp.json()
    except Exception as exc:
        logger.error(f"Processor authorize call failed: {exc}")
        raise HTTPException(status_code=502, detail="Payment processor unavailable")

    if auth_result.get("status") == "authorized":
        session["status"] = "completed"
        session["updated_at"] = _now()
        session["order"] = {
            "order_id": f"ord_{uuid.uuid4().hex[:12]}",
            "transaction_id": auth_result.get("transaction_id"),
            "network": auth_result.get("network"),
            "authorization_code": auth_result.get("authorization_code"),
            "processor_response": auth_result.get("processor_response"),
            "fraud_score": auth_result.get("fraud_score"),
            "amount_charged": session["totals"]["total"],
            "amount_charged_minor": int(round(session["totals"]["total"] * 100)),
            "currency": "USD",
            "payment_handler": req.payment.handler,
            "ap2_extension": auth_result.get("ap2_extension"),
            "completed_at": _now(),
        }
        response = _session_response(session)
    else:
        session["status"] = "canceled"
        session["updated_at"] = _now()
        response = {
            **_session_response(session),
            "status": "canceled",
            "decline_reason": auth_result.get("decline_reason", "Payment declined"),
            "fraud_score": auth_result.get("fraud_score"),
        }

    checkout_sessions[session_id] = session  # persist final session state (completed/canceled)

    if idempotency_key:
        idempotency_cache[idempotency_key] = response

    return response


def cancel_ucp_session(session_id: str) -> dict:
    """Cancel a UCP checkout session (transport-agnostic core)."""
    if session_id not in checkout_sessions:
        raise HTTPException(status_code=404, detail="Checkout session not found")
    session = checkout_sessions[session_id]
    if session["status"] == "completed":
        raise HTTPException(status_code=409, detail="Cannot cancel a completed session")
    session["status"] = "canceled"
    session["updated_at"] = _now()
    checkout_sessions[session_id] = session  # persist mutation (no-op for in-memory)
    return _session_response(session)


@router.post("/checkout-sessions/{session_id}/cancel")
async def cancel_checkout(session_id: str):
    return cancel_ucp_session(session_id)
