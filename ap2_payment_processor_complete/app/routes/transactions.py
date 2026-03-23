"""API endpoints for transaction processing"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import uuid
from datetime import datetime, timezone

from app.fraud_detection import FraudDetectionEngine
from app.network_router import NetworkRouter
from app.mandate_validator import MandateValidator

router = APIRouter()
fraud_engine = FraudDetectionEngine(threshold=0.7)
network_router = NetworkRouter()
mandate_validator = MandateValidator()

# In-memory transaction store
transaction_store = {}

class TransactionRequest(BaseModel):
    payment_mandate_id: str
    merchant_id: str
    user_id: str
    amount: float
    currency: str = "USD"
    modality: str = "human_present"
    credential_ref: str = "visa_token_default"

@router.post("/authorize")
async def authorize_transaction(req: TransactionRequest):
    """Authorize transaction through payment network"""

    mandate = {
        "id": req.payment_mandate_id,
        "cart_mandate_id": req.payment_mandate_id,
        "modality": req.modality,
        "amount": req.amount,
        "credential_ref": req.credential_ref,
    }

    is_valid, errors = mandate_validator.validate_payment_mandate(mandate)
    if not is_valid:
        raise HTTPException(status_code=422, detail={"errors": errors})

    mandate["is_valid"] = True

    transaction = {
        "id": str(uuid.uuid4()),
        "merchant_id": req.merchant_id,
        "user_id": req.user_id,
        "amount": req.amount,
        "is_new_merchant": False,
        "recent_transaction_count": 0
    }

    fraud_score, fraud_reason = fraud_engine.calculate_fraud_score(transaction, mandate)

    if fraud_engine.should_decline(fraud_score):
        tx_record = {
            "transaction_id": transaction["id"],
            "status": "declined",
            "reason": fraud_reason,
            "fraud_score": fraud_score,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        transaction_store[transaction["id"]] = tx_record
        return tx_record

    success, network_response = await network_router.route_transaction(transaction, mandate)

    tx_record = {
        "transaction_id": transaction["id"],
        "status": "authorized",
        "amount": req.amount,
        "currency": req.currency,
        "fraud_score": fraud_score,
        "network": network_response.get("network"),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    transaction_store[transaction["id"]] = tx_record

    return tx_record

@router.get("/{transaction_id}")
async def get_transaction(transaction_id: str):
    """Get transaction status"""
    if transaction_id not in transaction_store:
        raise HTTPException(status_code=404, detail="Transaction not found")

    return transaction_store[transaction_id]

@router.post("/{transaction_id}/settle")
async def settle_transaction(transaction_id: str):
    """Mark transaction as settled"""
    if transaction_id not in transaction_store:
        raise HTTPException(status_code=404, detail="Transaction not found")

    transaction_store[transaction_id]["status"] = "settled"
    transaction_store[transaction_id]["settled_at"] = datetime.now(timezone.utc).isoformat()

    return transaction_store[transaction_id]
