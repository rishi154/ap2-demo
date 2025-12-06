"""DID-based Authentication & Authorization"""
from fastapi import HTTPException, Header
from typing import Optional, Literal
from app.crypto_utils import KeyManager, Signer
from app.did_utils import resolve_did_to_public_key
from app.database import SessionLocal
from app.models import User, Merchant, Agent
import logging

logger = logging.getLogger(__name__)

class DIDAuth:
    @staticmethod
    def verify_request_signature(
        did: str,
        request_data: dict,
        signature: str
    ) -> bool:
        """Verify that request was signed by DID owner"""
        try:
            # 1. Resolve DID to public key
            public_key_pem = resolve_did_to_public_key(did)
            public_key = KeyManager.load_public_key(public_key_pem)
            
            # 2. Verify signature
            is_valid = Signer.verify_signature(request_data, signature, public_key)
            
            logger.info(f"[AUTH] Signature verification for {did[:30]}...: {is_valid}")
            return is_valid
            
        except Exception as e:
            logger.error(f"[AUTH] Signature verification failed: {str(e)}")
            return False
    
    @staticmethod
    def verify_entity_exists(
        did: str,
        entity_type: Literal["user", "merchant", "agent"] = "user"
    ) -> bool:
        """Check if DID is registered in database"""
        db = SessionLocal()
        try:
            if entity_type == "user":
                entity = db.query(User).filter(User.did == did).first()
            elif entity_type == "merchant":
                entity = db.query(Merchant).filter(Merchant.did == did).first()
            elif entity_type == "agent":
                entity = db.query(Agent).filter(Agent.did == did).first()
            else:
                return False
            return entity is not None
        finally:
            db.close()
    
    @staticmethod
    def authenticate_request(
        did: str,
        request_data: dict,
        signature: Optional[str] = None,
        entity_type: Literal["user", "merchant", "agent"] = "user"
    ):
        """Full authentication: DID exists + signature valid"""
        
        # 1. Check DID is registered
        if not DIDAuth.verify_entity_exists(did, entity_type):
            raise HTTPException(
                status_code=401,
                detail=f"{entity_type.capitalize()} DID not registered: {did[:30]}..."
            )
        
        # 2. Verify signature if provided
        if signature:
            if not DIDAuth.verify_request_signature(did, request_data, signature):
                raise HTTPException(
                    status_code=401,
                    detail="Invalid signature"
                )
        
        logger.info(f"[AUTH] {entity_type.capitalize()} authentication successful for {did[:30]}...")
        return True
