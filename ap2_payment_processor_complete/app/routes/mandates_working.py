from fastapi import APIRouter, HTTPException
from app.models import IntentMandate, CartMandate, User
from app.database import get_db_session
from app.crypto_utils import KeyManager, Signer
import json
import uuid
from datetime import datetime, timedelta

router = APIRouter()

@router.post("/intent")
async def ingest_intent_mandate(req: dict):
    """Create intent mandate with proper ECDSA signature verification"""
    
    mandate = req
    user_id = mandate.get('user_id')
    user_signature = mandate.get('signature')
    
    if not user_signature:
        raise HTTPException(400, "Missing signature")

    # Data that was signed (exclude signature and expires_at)
    data_to_verify = {
        'user_id': mandate['user_id'],
        'intent_text': mandate['intent_text'],
        'conditions': mandate['conditions']
    }
    
    # Lookup user's registered public key from database
    session = get_db_session()
    try:
        user_record = session.query(User).filter_by(user_id=user_id).first()
        if not user_record:
            raise HTTPException(404, f"User '{user_id}' not registered")
        
        # Load user's specific public key
        user_public_key = KeyManager.load_public_key(user_record.public_key)
    finally:
        session.close()
    
    try:
        # Proper ECDSA signature verification using user's registered public key
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives import hashes
        from cryptography.exceptions import InvalidSignature
        
        from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
        
        json_string = json.dumps(data_to_verify, sort_keys=True, separators=(',', ':'))
        print(f"🔍 Backend: Verifying data: {json_string}")
        print(f"🔍 Backend: Signature length: {len(user_signature)}")
        
        # Convert raw signature (r,s) to DER format
        sig_bytes = bytes.fromhex(user_signature)
        r = int.from_bytes(sig_bytes[:32], 'big')
        s = int.from_bytes(sig_bytes[32:], 'big')
        der_sig = encode_dss_signature(r, s)
        
        # Verify ECDSA signature with user's registered public key
        user_public_key.verify(
            der_sig,
            json_string.encode('utf-8'),
            ec.ECDSA(hashes.SHA256())
        )
        
        print(f"✓ ECDSA signature verified for {user_id} using their registered public key")

    except InvalidSignature:
        print(f"❌ Invalid ECDSA signature")
        raise HTTPException(400, "Invalid signature")
    except Exception as e:
        print(f"❌ Signature verification error: {str(e)}")
        raise HTTPException(400, f"Signature verification failed: {str(e)}")

    # Store with verification status - fix datetime issue
    mandate_id = f"intent_{uuid.uuid4()}"
    session = get_db_session()
    try:
        db_mandate = IntentMandate(
            id=mandate_id,
            user_id=user_id,
            intent_text=mandate['intent_text'],
            conditions=mandate.get('conditions'),
            signature=user_signature,
            expires_at=datetime.utcnow() + timedelta(days=30)  # Use datetime object
        )
        session.add(db_mandate)
        session.commit()
    finally:
        session.close()
    
    return {"mandate_id": mandate_id, "status": "verified"}

@router.post("/cart")
async def ingest_cart_mandate(req: dict):
    """Create cart mandate with dual signature verification"""
    mandate = req
    merchant_signature = mandate.get('merchant_signature')
    user_signature = mandate.get('user_signature')
    
    if not merchant_signature or not user_signature:
        raise HTTPException(400, "Missing signatures")

    # Data that was signed (exclude signatures)
    data_to_verify = {
        'merchant_id': mandate['merchant_id'],
        'user_id': mandate['user_id'],
        'items': mandate['items'],
        'total_price': mandate['total_price']
    }
    
    # Lookup both users' registered public keys from database
    session = get_db_session()
    try:
        merchant_record = session.query(User).filter_by(user_id=mandate['merchant_id']).first()
        if not merchant_record:
            raise HTTPException(404, f"Merchant '{mandate['merchant_id']}' not registered")
        
        user_record = session.query(User).filter_by(user_id=mandate['user_id']).first()
        if not user_record:
            raise HTTPException(404, f"User '{mandate['user_id']}' not registered")
        
        # Load their specific public keys
        merchant_public_key = KeyManager.load_public_key(merchant_record.public_key)
        user_public_key = KeyManager.load_public_key(user_record.public_key)
    finally:
        session.close()
    
    try:
        # Proper ECDSA signature verification using registered public keys
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives import hashes
        from cryptography.exceptions import InvalidSignature
        
        from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
        
        json_string = json.dumps(data_to_verify, sort_keys=True, separators=(',', ':'))
        
        # Convert raw signatures (r,s) to DER format
        merchant_sig_bytes = bytes.fromhex(merchant_signature)
        merchant_r = int.from_bytes(merchant_sig_bytes[:32], 'big')
        merchant_s = int.from_bytes(merchant_sig_bytes[32:], 'big')
        merchant_der_sig = encode_dss_signature(merchant_r, merchant_s)
        
        user_sig_bytes = bytes.fromhex(user_signature)
        user_r = int.from_bytes(user_sig_bytes[:32], 'big')
        user_s = int.from_bytes(user_sig_bytes[32:], 'big')
        user_der_sig = encode_dss_signature(user_r, user_s)
        
        # Verify both ECDSA signatures with their registered public keys
        merchant_public_key.verify(
            merchant_der_sig,
            json_string.encode('utf-8'),
            ec.ECDSA(hashes.SHA256())
        )
        
        user_public_key.verify(
            user_der_sig,
            json_string.encode('utf-8'),
            ec.ECDSA(hashes.SHA256())
        )
        
        print("✓ Both ECDSA signatures verified using their registered public keys")
        
    except InvalidSignature:
        raise HTTPException(400, "Invalid signature")
    except Exception as e:
        raise HTTPException(400, f"Signature verification failed: {str(e)}")
    
    mandate_id = f"cart_{uuid.uuid4()}"
    return {"mandate_id": mandate_id, "status": "verified"}