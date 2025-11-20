"""API endpoints for transaction processing"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import uuid
from datetime import datetime

from app.fraud_detection import FraudDetectionEngine
from app.network_router import NetworkRouter

router = APIRouter()
fraud_engine = FraudDetectionEngine(threshold=0.7)
network_router = NetworkRouter()

# In-memory transaction store
transaction_store = {}

class TransactionRequest(BaseModel):
    payment_mandate_id: str
    merchant_id: str
    user_id: str
    amount: float
    currency: str = "USD"

@router.post("/authorize")
async def authorize_transaction(req: TransactionRequest):
    """Authorize transaction through payment network"""

    mandate = {
        "id": req.payment_mandate_id,
        "modality": "human_present",
        "is_valid": True
    }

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
            "created_at": datetime.utcnow().isoformat()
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
        "created_at": datetime.utcnow().isoformat()
    }
    transaction_store[transaction["id"]] = tx_record

    return tx_record

@router.get("/{transaction_id}")
async def get_transaction(transaction_id: str):
    """Get transaction status"""
    if transaction_id not in transaction_store:
        raise HTTPException(status_code=404, detail="Transaction not found")

    return transaction_store[transaction_id]

@router.post("/settle")
async def settle_transaction(transaction_id: str):
    """Mark transaction as settled"""
    if transaction_id not in transaction_store:
        raise HTTPException(status_code=404, detail="Transaction not found")

    transaction_store[transaction_id]["status"] = "settled"
    transaction_store[transaction_id]["settled_at"] = datetime.utcnow().isoformat()

    return transaction_store[transaction_id]
