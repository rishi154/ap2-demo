"""Mandate management endpoints"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.mandate_service import (
    store_intent_mandate,
    store_cart_mandate,
    store_payment_mandate,
    get_mandate,
    generate_nonce
)
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

class MandateSubmission(BaseModel):
    mandate: dict
    user_signature: str

@router.post("/intent")
async def submit_intent_mandate(submission: MandateSubmission):
    """Submit user-signed intent mandate"""
    mandate = submission.mandate
    mandate['signature'] = submission.user_signature
    
    result = store_intent_mandate(mandate)
    return result

@router.post("/cart")
async def submit_cart_mandate(submission: MandateSubmission):
    """Submit user-signed cart mandate"""
    mandate = submission.mandate
    # Cart mandate has dual signatures (user + merchant)
    
    result = store_cart_mandate(mandate)
    return result

@router.post("/payment")
async def submit_payment_mandate(submission: MandateSubmission):
    """Submit user-signed payment mandate"""
    mandate = submission.mandate
    mandate['signature'] = submission.user_signature
    
    result = store_payment_mandate(mandate)
    return result

@router.get("/nonce")
async def get_nonce():
    """Generate nonce for mandate"""
    return {"nonce": generate_nonce()}

@router.get("/{mandate_type}/{mandate_id}")
async def retrieve_mandate(mandate_type: str, mandate_id: str):
    """Retrieve stored mandate"""
    mandate = get_mandate(mandate_id, mandate_type)
    if not mandate:
        raise HTTPException(404, "Mandate not found")
    
    result = {
        "mandate_id": mandate.id,
        "type": mandate_type,
        "created_at": mandate.created_at.isoformat(),
        "is_valid": mandate.is_valid
    }
    
    if mandate_type == "cart":
        result.update({
            "user_id": mandate.user_id,
            "merchant_id": mandate.merchant_id,
            "items": mandate.items,
            "total_price": mandate.total_price
        })
    elif mandate_type == "payment":
        result.update({
            "cart_mandate_id": mandate.cart_mandate_id,
            "amount": mandate.amount,
            "modality": mandate.modality,
            "credential_ref": mandate.credential_ref
        })
    
    return result

@router.get("/user/{user_did:path}")
async def get_user_mandates(user_did: str):
    """Get all mandates for a user"""
    from app.database import SessionLocal
    from app.models import CartMandate, PaymentMandate
    
    db = SessionLocal()
    try:
        cart_mandates = db.query(CartMandate).filter_by(user_id=user_did).all()
        
        return {
            "user_did": user_did,
            "cart_mandates": [
                {
                    "mandate_id": m.id,
                    "merchant_id": m.merchant_id,
                    "total_price": m.total_price,
                    "created_at": m.created_at.isoformat(),
                    "is_valid": m.is_valid
                }
                for m in cart_mandates
            ]
        }
    finally:
        db.close()
