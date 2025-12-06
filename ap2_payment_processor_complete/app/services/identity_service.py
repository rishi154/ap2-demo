"""Identity service - DID and authentication operations"""
from app.crypto_utils import KeyManager
from app.did_utils import DIDManager
from app.key_manager import encrypt_private_key, decrypt_private_key

class IdentityService:
    """Handles DID generation, resolution, and authentication"""
    
    @staticmethod
    def create_identity():
        """Generate new identity with DID, keys, and DID document"""
        private_key, public_key = KeyManager.generate_key_pair()
        private_key_pem = KeyManager.serialize_private_key(private_key)
        public_key_pem = KeyManager.serialize_public_key(public_key)
        did = DIDManager.generate_did_from_public_key(public_key)
        did_document = DIDManager.did_to_did_document(did, public_key_pem)
        
        return {
            'did': did,
            'public_key': public_key_pem,
            'private_key_encrypted': encrypt_private_key(private_key_pem),
            'did_document': did_document
        }
    
    @staticmethod
    def resolve_did(did: str):
        """Resolve DID to public key from database"""
        from app.database import SessionLocal
        from app.models import User, Merchant, Agent
        
        db = SessionLocal()
        try:
            for model in [User, Merchant, Agent]:
                entity = db.query(model).filter(model.did == did).first()
                if entity:
                    return entity.public_key
            raise ValueError(f"DID not found: {did}")
        finally:
            db.close()
    
    @staticmethod
    def verify_signature(did: str, message: str, signature: str) -> bool:
        """Verify signature against DID"""
        from app.crypto_utils import Signer
        public_key_pem = IdentityService.resolve_did(did)
        return Signer.verify_signature(public_key_pem, message, signature)
