"""Mandate verification and storage service"""
from app.database import SessionLocal
from app.models import IntentMandate, CartMandate, PaymentMandate
from app.crypto_utils import Signer, KeyManager
from app.did_utils import resolve_did_to_public_key
from datetime import datetime
from fastapi import HTTPException
import logging
import secrets

logger = logging.getLogger(__name__)

# Nonce tracking (in-memory for POC, use Redis in production)
used_nonces = set()

def generate_nonce():
    """Generate unique nonce"""
    return secrets.token_hex(16)

def verify_nonce(nonce: str):
    """Check if nonce already used (replay protection)"""
    if nonce in used_nonces:
        raise HTTPException(400, "Nonce already used - replay attack detected")
    used_nonces.add(nonce)
    return True

def verify_mandate_signature(mandate_data: dict, signature: str, signer_did: str):
    """Verify ECDSA signature on mandate"""
    try:
        # Resolve DID to public key
        public_key_pem = resolve_did_to_public_key(signer_did)
        public_key = KeyManager.load_public_key(public_key_pem)
        
        # Verify signature
        is_valid = Signer.verify_signature(mandate_data, signature, public_key)
        
        if not is_valid:
            raise HTTPException(401, f"Invalid signature from {signer_did[:30]}...")
        
        return True
    except Exception as e:
        raise HTTPException(401, f"Signature verification failed: {str(e)}")

def verify_mandate_expiration(expires_at: str):
    """Check mandate hasn't expired"""
    expiry = datetime.fromisoformat(expires_at.replace('Z', '+00:00'))
    if expiry < datetime.now(expiry.tzinfo):
        raise HTTPException(400, "Mandate expired")
    return True

def store_intent_mandate(mandate: dict):
    """Store intent mandate in database"""
    db = SessionLocal()
    try:
        # Verify nonce
        verify_nonce(mandate.get('nonce'))
        
        # Signature verification. In STRICT mode every mandate must carry a real
        # signature — the demo_sig_ shortcut is refused. In permissive (demo) mode
        # a demo_sig_ signature skips verification for local testing.
        from app.config import settings
        is_demo_sig = str(mandate.get('signature', '')).startswith('demo_sig_')
        logger.info(f"[MANDATE] signature prefix: {str(mandate.get('signature',''))[:20]!r}")
        if is_demo_sig and settings.STRICT_MANDATE_VERIFICATION:
            raise HTTPException(
                401,
                "STRICT_MANDATE_VERIFICATION is on: demo_sig_ signatures are not accepted",
            )
        if not is_demo_sig:
            verify_mandate_signature(
                mandate['data'],
                mandate['signature'],
                mandate['user_did']
            )
        
        # Verify expiration
        verify_mandate_expiration(mandate['expires_at'])
        
        # Store in database
        db_mandate = IntentMandate(
            id=mandate['mandate_id'],
            user_id=mandate['user_did'],
            intent_text=mandate['data']['intent'],
            conditions=mandate['data'].get('conditions'),
            signature=mandate['signature'],
            created_at=datetime.fromisoformat(mandate['created_at'].replace('Z', '+00:00')),
            expires_at=datetime.fromisoformat(mandate['expires_at'].replace('Z', '+00:00')),
            is_valid=True
        )
        db.add(db_mandate)
        db.commit()
        
        return {"status": "stored", "mandate_id": mandate['mandate_id']}
    finally:
        db.close()

def store_cart_mandate(mandate: dict):
    """Store cart mandate in database"""
    db = SessionLocal()
    try:
        # Verify nonce
        verify_nonce(mandate.get('nonce'))
        
        # Verify user signature
        verify_mandate_signature(
            mandate['data'],
            mandate['signatures']['user'],
            mandate['user_did']
        )
        
        # Verify merchant signature
        verify_mandate_signature(
            mandate['data'],
            mandate['signatures']['merchant'],
            mandate['merchant_did']
        )
        
        # Verify expiration
        verify_mandate_expiration(mandate['expires_at'])
        
        # Store in database
        db_mandate = CartMandate(
            id=mandate['mandate_id'],
            intent_mandate_id=mandate.get('intent_mandate_id'),
            merchant_id=mandate['merchant_did'],
            user_id=mandate['user_did'],
            items=mandate['data']['items'],
            total_price=mandate['data']['total_price'],
            merchant_signature=mandate['signatures']['merchant'],
            user_signature=mandate['signatures']['user'],
            created_at=datetime.fromisoformat(mandate['created_at'].replace('Z', '+00:00')),
            is_valid=True
        )
        db.add(db_mandate)
        db.commit()
        
        return {"status": "stored", "mandate_id": mandate['mandate_id']}
    finally:
        db.close()

def store_payment_mandate(mandate: dict):
    """Store payment mandate in database"""
    db = SessionLocal()
    try:
        # Verify nonce
        verify_nonce(mandate.get('nonce'))
        
        # Verify user signature
        verify_mandate_signature(
            mandate['data'],
            mandate['signature'],
            mandate['user_did']
        )
        
        # Verify expiration
        verify_mandate_expiration(mandate['expires_at'])
        
        # Store in database
        db_mandate = PaymentMandate(
            id=mandate['mandate_id'],
            cart_mandate_id=mandate['data']['cart_mandate_id'],
            modality=mandate['data']['modality'],
            amount=mandate['data']['amount'],
            credential_ref=mandate['data']['credential_ref'],
            created_at=datetime.fromisoformat(mandate['created_at'].replace('Z', '+00:00')),
            is_valid=True
        )
        db.add(db_mandate)
        db.commit()
        
        return {"status": "stored", "mandate_id": mandate['mandate_id']}
    finally:
        db.close()

def get_mandate(mandate_id: str, mandate_type: str):
    """Retrieve mandate from database"""
    db = SessionLocal()
    try:
        if mandate_type == "intent":
            return db.query(IntentMandate).filter_by(id=mandate_id).first()
        elif mandate_type == "cart":
            return db.query(CartMandate).filter_by(id=mandate_id).first()
        elif mandate_type == "payment":
            return db.query(PaymentMandate).filter_by(id=mandate_id).first()
    finally:
        db.close()
