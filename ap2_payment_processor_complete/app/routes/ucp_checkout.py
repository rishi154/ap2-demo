"""UCP Payment Processor endpoints.

The processor is a pure payment backend. It does not own the product catalog
or checkout sessions — those belong to the Merchant Server (port 8081).

What the processor owns:
  POST /mandates/intent          — buyer's intent pre-authorisation
  POST /mandates/cart            — buyer's cart pre-authorisation
  POST /payments/authorize       — fraud scoring + Global Payments call (called by merchant)
  POST /payments/fraud-preview   — read-only fraud score preview (called by merchant)
"""
from fastapi import APIRouter, HTTPException, Header, Request
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import uuid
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
from app.ucp_auth import enforce_ucp_auth

router = APIRouter()
fraud_engine = FraudDetectionEngine(threshold=0.7)
mandate_validator = MandateValidator()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------- #
# AP2 Mandate creation                                                         #
# Mandates are buyer pre-authorisations — they live on the processor because  #
# "I authorise this processor to charge me" is a processor-level statement.   #
# --------------------------------------------------------------------------- #

class UCPIntentMandateRequest(BaseModel):
    user_did: str
    intent: str
    max_amount: float
    mandate_id: Optional[str] = None
    l2_mandate: Optional[str] = None   # SD-JWT IntentMandate signed by user


class UCPCartMandateRequest(BaseModel):
    user_did: str
    merchant_id: str = "system_merchant"
    items: List[Dict[str, Any]]
    total_price: float
    intent_mandate_id: Optional[str] = None
    mandate_id: Optional[str] = None


@router.post("/mandates/intent", status_code=201)
async def create_ucp_intent_mandate(
    request: Request,
    req: UCPIntentMandateRequest,
    ucp_agent: Optional[str] = Header(None, alias="UCP-Agent"),
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
):
    """Create an intent mandate for a UCP+AP2 flow.

    If an L2 SD-JWT IntentMandate is supplied it is verified against the user's
    did:key DID before the mandate record is stored.  The raw SD-JWT is kept in
    the signature field so the processor can retrieve the agent cnf.jwk later.
    """
    await enforce_ucp_auth(request, ucp_agent, x_signature)

    from app.models import IntentMandate
    from app.database import get_db_session
    from datetime import timedelta
    from app.mandate_verifier import verify_l2_mandate
    from app.config import settings

    # Verify the L2 SD-JWT when present. In STRICT mode a signed L2 is mandatory
    # and the stored mandate is only marked valid once that signature verifies.
    l2_verified = False
    signature_value = f"ucp_sig_{uuid.uuid4().hex[:16]}"   # fallback placeholder
    if not req.l2_mandate and settings.STRICT_MANDATE_VERIFICATION:
        raise HTTPException(
            status_code=422,
            detail="STRICT_MANDATE_VERIFICATION is on: a signed L2 IntentMandate (l2_mandate) is required",
        )
    if req.l2_mandate:
        ok, l2_claims = verify_l2_mandate(req.l2_mandate, req.user_did)
        if not ok:
            raise HTTPException(
                status_code=401,
                detail=f"L2 IntentMandate verification failed: {l2_claims.get('error')}"
            )
        l2_verified = True
        signature_value = req.l2_mandate   # store the real SD-JWT

    mandate_id = req.mandate_id or f"intent_ucp_{uuid.uuid4().hex[:12]}"
    db = get_db_session()
    try:
        m = IntentMandate(
            id=mandate_id,
            user_id=req.user_did,
            intent_text=req.intent,
            conditions=json.dumps({"max_price": req.max_amount}),
            signature=signature_value,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None),
            expires_at=(datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=24)),
            # In STRICT mode validity is earned by a verified L2 signature; in
            # permissive demo mode the mandate is optimistically valid as before.
            is_valid=(l2_verified if settings.STRICT_MANDATE_VERIFICATION else True),
        )
        db.add(m)
        db.commit()
    finally:
        db.close()
    return {
        "mandate_id": mandate_id,
        "status": "created",
        "type": "intent",
        "l2_verified": l2_verified,
    }


@router.post("/mandates/cart", status_code=201)
async def create_ucp_cart_mandate(
    request: Request,
    req: UCPCartMandateRequest,
    ucp_agent: Optional[str] = Header(None, alias="UCP-Agent"),
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
):
    """Create a cart mandate for a UCP+AP2 flow."""
    await enforce_ucp_auth(request, ucp_agent, x_signature)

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


# --------------------------------------------------------------------------- #
# Payment authorization — called by the Merchant Server at session completion  #
# --------------------------------------------------------------------------- #

class PaymentAuthorizeRequest(BaseModel):
    user_id: str
    user_did: Optional[str] = None
    amount: float
    currency: str = "USD"
    merchant_id: str = "merchant_ucp"
    product_name: str = "Product"
    product_id: str = "PROD001"
    credential_ref: str = "visa_token_default"
    modality: str = "human_not_present"
    ap2_mandate: Optional[Dict[str, Any]] = None       # intent+cart mandate IDs from merchant
    verified_payment: Optional[Dict[str, Any]] = None  # SD-JWT claims verified by merchant
    # Verifiable Intent mandate chain
    l2_mandate: Optional[str] = None          # SD-JWT IntentMandate (to extract agent key)
    l3a_mandate: Optional[str] = None         # SD-JWT PaymentMandate signed by agent
    l3b_checkout_hash: Optional[str] = None   # checkout_hash extracted from merchant-verified L3b
    # Set True once an AP2 PaymentMandate.user_authorization has been cryptographically
    # verified upstream (see app/ap2_spec/authorization.py). Satisfies STRICT in lieu of
    # the SD-JWT l2/l3a/l3b chain — the two mandate proof forms are equivalent.
    ap2_authorization_verified: bool = False


class FraudPreviewRequest(BaseModel):
    user_id: str
    amount: float
    ap2_mandate: Optional[Dict[str, Any]] = None


@router.post("/payments/authorize")
async def authorize_payment(req: PaymentAuthorizeRequest):
    """Authorize a payment on behalf of the Merchant Server.

    Steps:
      1. Validate AP2 mandate chain (if present) against this processor's database
      2. Run fraud engine — AP2 valid mandate reduces score by ~10%
      3. Call Global Payments via payment_network_agent
      4. Return authorization result to merchant
    """
    transaction_id = str(uuid.uuid4())

    # STRICT mode: the cryptographic mandate chain (L2 → L3a → cross-reference to
    # L3b) is mandatory. The fraud-time DB-flag check (validate_ap2_chain) below is
    # a convenience, not proof, so it can never stand in for the real signatures.
    from app.config import settings
    if settings.STRICT_MANDATE_VERIFICATION and not req.ap2_authorization_verified:
        missing = [
            name
            for name, value in (
                ("l2_mandate", req.l2_mandate),
                ("l3a_mandate", req.l3a_mandate),
                ("l3b_checkout_hash", req.l3b_checkout_hash),
            )
            if not value
        ]
        if missing:
            raise HTTPException(
                status_code=422,
                detail=(
                    "STRICT_MANDATE_VERIFICATION is on: provide either a verified AP2 "
                    f"authorization or the SD-JWT chain; missing: {missing}"
                ),
            )

    # Build mandate for fraud engine
    if req.ap2_mandate:
        chain_valid, chain_errors = validate_ap2_chain(req.ap2_mandate)
        if not chain_valid:
            raise HTTPException(status_code=422, detail={"ap2_chain_errors": chain_errors})
        mandate = build_ap2_mandate_for_fraud(req.ap2_mandate, req.amount)
        ap2_extension = req.ap2_mandate
    else:
        mandate = {
            "id": transaction_id,
            "cart_mandate_id": transaction_id,
            "modality": req.modality,
            "amount": req.amount,
            "credential_ref": req.credential_ref,
        }
        is_valid, errors = mandate_validator.validate_payment_mandate(mandate)
        if not is_valid:
            raise HTTPException(status_code=422, detail={"mandate_errors": errors})
        mandate["is_valid"] = True
        ap2_extension = None

    mandate["is_valid"] = True

    # Fraud scoring
    transaction = {
        "id": transaction_id,
        "merchant_id": req.merchant_id,
        "user_id": req.user_id,
        "amount": req.amount,
        "is_new_merchant": False,
        "recent_transaction_count": 0,
    }
    fraud_score, fraud_reason = fraud_engine.calculate_fraud_score(transaction, mandate)

    if fraud_engine.should_decline(fraud_score):
        return {
            "status": "declined",
            "transaction_id": transaction_id,
            "fraud_score": round(fraud_score, 3),
            "decline_reason": fraud_reason,
        }

    # Verify Verifiable Intent mandate chain (L2 → L3a → cross-reference)
    if req.l3a_mandate:
        from app.mandate_verifier import verify_l3a_mandate, verify_cross_reference, _decode_sd_jwt
        import json as _json

        # Decode L2 to extract the agent's cnf.jwk
        if not req.l2_mandate:
            raise HTTPException(status_code=422, detail="l3a_mandate requires l2_mandate to extract agent key")
        try:
            _, l2_payload, _, _, _, _ = _decode_sd_jwt(req.l2_mandate)
            agent_jwk = l2_payload.get("cnf", {}).get("jwk")
            if not agent_jwk:
                raise HTTPException(status_code=422, detail="L2 mandate missing cnf.jwk (agent key)")
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Cannot decode L2 mandate: {exc}")

        # Verify L3a signature and extract transaction_id
        ok, l3a_claims = verify_l3a_mandate(req.l3a_mandate, agent_jwk)
        if not ok:
            raise HTTPException(
                status_code=401,
                detail=f"L3a PaymentMandate verification failed: {l3a_claims.get('error')}"
            )

        # Verify cross-reference: sha256(L3a.transaction_id) == L3b.checkout_hash
        if req.l3b_checkout_hash:
            l3a_txn_id = l3a_claims.get("transaction_id")
            if not l3a_txn_id:
                raise HTTPException(status_code=422, detail="L3a mandate missing transaction_id")
            if not verify_cross_reference(l3a_txn_id, req.l3b_checkout_hash):
                raise HTTPException(
                    status_code=422,
                    detail="Mandate cross-reference failed: L3a.transaction_id does not match L3b.checkout_hash"
                )

    # Route through payment network agent → Global Payments
    from app.agent.payment_network_agent import run_payment_network_agent

    # Use card details from verified SD-JWT credential if present; fall back to test defaults
    vp = req.verified_payment or {}
    gp_result = await run_payment_network_agent(
        transaction_id=transaction_id,
        amount=req.amount,
        currency=req.currency,
        credential_ref=vp.get("payment_token") or req.credential_ref,
        merchant_id=req.merchant_id,
        product_name=req.product_name,
        product_id=req.product_id,
        payment_mandate_id=None,
        card_number=vp.get("card_number"),
        exp_month=vp.get("exp_month"),
        exp_year=vp.get("exp_year"),
        cvv=vp.get("cvv"),
    )

    if gp_result["status"] not in ("authorized",):
        auth_result = gp_result.get("authorization_result", {})
        return {
            "status": "declined",
            "transaction_id": transaction_id,
            "fraud_score": round(fraud_score, 3),
            "decline_reason": auth_result.get("error", "Payment declined by network"),
            "network": gp_result.get("network"),
        }

    auth_result = gp_result["authorization_result"]
    return {
        "status": "authorized",
        "transaction_id": auth_result.get("transaction_id", transaction_id),
        "authorization_code": auth_result.get("authorization_code"),
        "processor_response": auth_result.get("processor_response"),
        "network": gp_result.get("network"),
        "fraud_score": round(fraud_score, 3),
        "ap2_extension": build_extension_summary(ap2_extension) if ap2_extension else None,
    }


@router.post("/payments/fraud-preview")
async def fraud_preview(req: FraudPreviewRequest):
    """Return fraud scores with and without AP2 — called by merchant before completion."""
    base_txn = {
        "id": "preview",
        "merchant_id": "merchant_ucp",
        "user_id": req.user_id,
        "amount": req.amount,
        "is_new_merchant": False,
        "recent_transaction_count": 0,
    }
    mandate_no_ap2 = {
        "id": "preview",
        "cart_mandate_id": "preview",
        "modality": "human_not_present",
        "amount": req.amount,
        "credential_ref": "visa_token_default",
        "is_valid": False,
    }
    score_without, _ = fraud_engine.calculate_fraud_score(base_txn, mandate_no_ap2)
    score_with, _ = fraud_engine.calculate_fraud_score(base_txn, {**mandate_no_ap2, "is_valid": True})

    return {
        "amount": req.amount,
        "fraud_score_without_ap2": round(score_without, 3),
        "fraud_score_with_ap2": round(score_with, 3),
        "reduction": round(score_without - score_with, 3),
        "threshold": fraud_engine.threshold,
        "would_decline_without_ap2": fraud_engine.should_decline(score_without),
        "would_decline_with_ap2": fraud_engine.should_decline(score_with),
    }
