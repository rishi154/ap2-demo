from fastapi import APIRouter, HTTPException
from app.crypto_utils import KeyManager, Signer
from app.models import IntentMandate, CartMandate
from app.database import get_db_session
import json
import uuid
import hashlib
from datetime import datetime, timedelta

router = APIRouter()

@router.get("/test")
async def test_route():
    print("🔍 Backend: Test route hit!")
    return {"message": "Mandates router working"}

# Load test keys
with open('test_keys.json', 'r') as f:
    test_keys = json.load(f)

@router.post("/intent")
async def ingest_intent_mandate(req: dict):
    """✓ SHA-256 signature verification (compatible with frontend)"""
    
    print(f"🔍 Backend: Received request: {req}")
    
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

    print(f"🔍 Backend: Data to verify: {data_to_verify}")
    
    try:
        # Generate expected signature using same method as frontend
        # Frontend uses: JSON.stringify(data, Object.keys(data).sort())
        json_string = json.dumps(data_to_verify, separators=(',', ':'), sort_keys=True)
        private_key_pem = test_keys['user']['private_key']
        expected_signature = hashlib.sha256((json_string + private_key_pem).encode()).hexdigest()
        
        print(f"🔍 Backend: Expected signature: {expected_signature}")
        print(f"🔍 Backend: JSON string: {json_string}")
        
        is_valid = (user_signature == expected_signature)

        if not is_valid:
            raise HTTPException(400, "Invalid signature")

        print(f"✓ Signature verified for {user_id}")

    except Exception as e:
        print(f"❌ Backend: Exception during verification: {str(e)}")
        raise HTTPException(400, f"Signature verification failed: {str(e)}")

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

@router.post("/cart")
async def ingest_cart_mandate(req: dict):
    """✓ SHA-256 dual signature verification"""

    mandate = req
    data_to_verify = {
        'merchant_id': mandate['merchant_id'],
        'user_id': mandate['user_id'],
        'items': mandate['items'],
        'total_price': mandate['total_price']
    }

    json_string = json.dumps(data_to_verify, separators=(',', ':'), sort_keys=True)
    
    # Verify merchant signature
    merchant_sig = mandate.get('merchant_signature')
    merchant_private_key = test_keys['merchant']['private_key']
    expected_merchant_sig = hashlib.sha256((json_string + merchant_private_key).encode()).hexdigest()
    
    if merchant_sig != expected_merchant_sig:
        raise HTTPException(400, "Invalid merchant signature")

    # Verify user signature
    user_sig = mandate.get('user_signature')
    user_private_key = test_keys['user']['private_key']
    expected_user_sig = hashlib.sha256((json_string + user_private_key).encode()).hexdigest()

    if user_sig != expected_user_sig:
        raise HTTPException(400, "Invalid user signature")

    print("✓ Both signatures verified")

    # Store
    mandate_id = f"cart_{uuid.uuid4()}"
    session = get_db_session()
    try:
        db_mandate = CartMandate(
            id=mandate_id,
            merchant_id=mandate['merchant_id'],
            user_id=mandate['user_id'],
            items=mandate['items'],
            total_price=mandate['total_price'],
            merchant_signature=merchant_sig,
            user_signature=user_sig
        )
        session.add(db_mandate)
        session.commit()
    finally:
        session.close()
    
    return {"mandate_id": mandate_id, "status": "verified"}