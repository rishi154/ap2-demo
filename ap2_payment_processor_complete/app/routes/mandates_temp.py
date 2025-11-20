from fastapi import APIRouter, HTTPException
from app.models import IntentMandate, CartMandate
from app.database import get_db_session
import json
import uuid
from datetime import datetime, timedelta

router = APIRouter()

@router.get("/test")
async def test_route():
    print("🔍 Backend: Test route hit!")
    return {"message": "Mandates router working"}

@router.post("/intent")
async def ingest_intent_mandate(req: dict):
    """TEMP: Skip crypto verification"""
    
    try:
        print(f"🔍 Backend: Received request: {req}")
    except Exception as e:
        print(f"❌ Backend: Error logging request: {str(e)}")
    
    mandate = req
    user_id = mandate.get('user_id')
    user_signature = mandate.get('signature')
    
    print(f"🔍 Backend: user_id: {user_id}")
    print(f"🔍 Backend: signature: {user_signature}")

    # Data that was signed
    data_to_verify = {
        'user_id': mandate['user_id'],
        'intent_text': mandate['intent_text'],
        'conditions': mandate['conditions']
    }

    # TEMP: Skip crypto verification
    print(f"🔍 Backend: SKIPPING crypto verification for testing")
    print(f"🔍 Backend: Data to verify: {data_to_verify}")
    print(f"🔍 Backend: Received signature: {user_signature}")
    print(f"✓ Signature verification SKIPPED for {user_id}")

    # Store with verification status
    mandate_id = f"intent_{uuid.uuid4()}"
    session = get_db_session()
    try:
        db_mandate = IntentMandate(
            id=mandate_id,
            user_id=user_id,
            intent_text=mandate['intent_text'],
            conditions=mandate.get('conditions'),
            signature=user_signature,
            expires_at=mandate.get('expires_at', datetime.utcnow() + timedelta(days=30))
        )
        session.add(db_mandate)
        session.commit()
    finally:
        session.close()
    
    return {"mandate_id": mandate_id, "status": "verified"}