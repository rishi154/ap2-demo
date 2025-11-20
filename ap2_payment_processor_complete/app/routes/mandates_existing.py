"""API endpoints for mandate management"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, List
import uuid
from datetime import datetime, timedelta

from app.mandate_validator import MandateValidator

router = APIRouter()
validator = MandateValidator()

# In-memory storage (for demo - use database in production)
mandate_store = {}

class IntentMandateRequest(BaseModel):
    user_id: str
    intent_text: str
    conditions: Dict
    signature: str

class CartMandateRequest(BaseModel):
    merchant_id: str
    user_id: str
    items: List[Dict]
    total_price: float
    merchant_signature: str
    user_signature: str

class PaymentMandateRequest(BaseModel):
    cart_mandate_id: str
    modality: str
    amount: float
    credential_ref: str

@router.post("/intent")
async def ingest_intent_mandate(req: IntentMandateRequest):
    """Ingest Intent Mandate from Shopping Agent"""
    valid, errors = validator.validate_intent_mandate(req.dict())

    if not valid:
        raise HTTPException(status_code=400, detail={"errors": errors})

    mandate_id = str(uuid.uuid4())
    mandate_data = {
        "id": mandate_id,
        "type": "intent",
        "data": req.dict(),
        "created_at": datetime.utcnow().isoformat(),
        "is_valid": True
    }
    mandate_store[mandate_id] = mandate_data

    return {
        "mandate_id": mandate_id,
        "status": "validated",
        "type": "intent",
        "created_at": datetime.utcnow().isoformat()
    }

@router.post("/cart")
async def ingest_cart_mandate(req: CartMandateRequest):
    """Ingest Cart Mandate with dual signatures"""
    valid, errors = validator.validate_cart_mandate(req.dict())

    if not valid:
        raise HTTPException(status_code=400, detail={"errors": errors})

    mandate_id = str(uuid.uuid4())
    mandate_data = {
        "id": mandate_id,
        "type": "cart",
        "data": req.dict(),
        "created_at": datetime.utcnow().isoformat(),
        "is_valid": True
    }
    mandate_store[mandate_id] = mandate_data

    return {
        "mandate_id": mandate_id,
        "status": "validated",
        "type": "cart",
        "created_at": datetime.utcnow().isoformat()
    }

@router.post("/payment")
async def ingest_payment_mandate(req: PaymentMandateRequest):
    """Ingest Payment Mandate for authorization"""
    valid, errors = validator.validate_payment_mandate(req.dict())

    if not valid:
        raise HTTPException(status_code=400, detail={"errors": errors})

    mandate_id = str(uuid.uuid4())
    mandate_data = {
        "id": mandate_id,
        "type": "payment",
        "data": req.dict(),
        "created_at": datetime.utcnow().isoformat(),
        "is_valid": True
    }
    mandate_store[mandate_id] = mandate_data

    return {
        "mandate_id": mandate_id,
        "status": "validated",
        "type": "payment",
        "created_at": datetime.utcnow().isoformat()
    }

@router.get("/{mandate_id}")
async def get_mandate(mandate_id: str):
    """Retrieve mandate by ID"""
    if mandate_id not in mandate_store:
        raise HTTPException(status_code=404, detail="Mandate not found")

    mandate = mandate_store[mandate_id]
    return mandate

@router.post("/validate")
async def validate_mandate(mandate: Dict):
    """Validate mandate without storing"""
    mandate_type = mandate.get("type", "").lower()

    if mandate_type == "intent":
        valid, errors = validator.validate_intent_mandate(mandate)
    elif mandate_type == "cart":
        valid, errors = validator.validate_cart_mandate(mandate)
    elif mandate_type == "payment":
        valid, errors = validator.validate_payment_mandate(mandate)
    else:
        return {"valid": False, "errors": ["Unknown mandate type"]}

    return {"valid": valid, "errors": errors}
