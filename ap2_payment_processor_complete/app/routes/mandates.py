from fastapi import APIRouter, HTTPException
from app.crypto_utils import KeyManager, Signer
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

# Load test keys
with open('test_keys.json', 'r') as f:
    test_keys = json.load(f)

# Store public keys for verification
USER_PUBLIC_KEYS = {
    'user_demo': KeyManager.load_public_key(test_keys['user']['public_key'])
}

MERCHANT_PUBLIC_KEYS = {
    'merchant_demo_001': KeyManager.load_public_key(test_keys['merchant']['public_key'])
}


@router.post("/intent")
async def ingest_intent_mandate(req: dict):
    """✓ REAL signature verification"""
    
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

    # ✓ VERIFY with cryptography!
    print(f"🔍 Backend: Starting verification for {user_id}")
    print(f"🔍 Backend: Data to verify: {data_to_verify}")
    print(f"🔍 Backend: Received signature: {user_signature}")
    try:
        public_key = USER_PUBLIC_KEYS.get(user_id)
        is_valid = Signer.verify_signature(
            data_to_verify,
            user_signature,
            public_key
        )

        if not is_valid:
            raise HTTPException(400, "Invalid signature")

        print(f"🔍 Backend: Verifying signature for {user_id}")
        print(f"🔍 Backend: Data to verify: {data_to_verify}")
        print(f"🔍 Backend: JSON string: {json.dumps(data_to_verify, sort_keys=True)}")
        print(f"🔍 Backend: Received signature: {user_signature}")
        print(f"✓ Signature verified for {user_id}")

    except Exception as e:
        print(f"❌ Backend: Exception during verification: {str(e)}")
        print(f"❌ Backend: Exception type: {type(e).__name__}")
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
    """✓ REAL dual signature verification"""

    mandate = req

    # Data that BOTH parties signed
    data_to_verify = {
        'merchant_id': mandate['merchant_id'],
        'user_id': mandate['user_id'],
        'items': mandate['items'],
        'total_price': mandate['total_price']
    }

    # ✓ VERIFY MERCHANT SIGNATURE
    merchant_sig = mandate.get('merchant_signature')
    merchant_public = MERCHANT_PUBLIC_KEYS['merchant_demo_001']

    if not Signer.verify_signature(data_to_verify, merchant_sig, merchant_public):
        raise HTTPException(400, "Invalid merchant signature")

    print("✓ Merchant signature verified")

    # ✓ VERIFY USER SIGNATURE
    user_sig = mandate.get('user_signature')
    user_public = USER_PUBLIC_KEYS['user_demo']

    if not Signer.verify_signature(data_to_verify, user_sig, user_public):
        raise HTTPException(400, "Invalid user signature")

    print("✓ User signature verified")

    # Both verified - store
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