"""DID:key implementation for decentralized identity"""
import base58
import hashlib
from cryptography.hazmat.primitives import serialization

class DIDManager:
    """Minimal DID:key implementation"""
    
    @staticmethod
    def generate_did_from_public_key(public_key):
        """
        Generate did:key from ECDSA P-256 public key
        Format: did:key:z<multibase-multicodec-pubkey>
        """
        # Serialize public key to compressed format
        public_key_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.CompressedPoint
        )
        
        # Multicodec prefix for P-256 public key (0x1200)
        multicodec_prefix = b'\x12\x00'
        
        # Combine prefix + public key
        multicodec_key = multicodec_prefix + public_key_bytes
        
        # Base58 encode
        encoded = base58.b58encode(multicodec_key).decode('utf-8')
        
        # Return did:key format
        return f"did:key:z{encoded}"
    
    @staticmethod
    def resolve_did_to_public_key(did: str, crypto_utils_module):
        """
        Resolve did:key to public key
        Returns public key object
        """
        if not did.startswith("did:key:z"):
            raise ValueError("Invalid DID format. Must start with 'did:key:z'")
        
        # Extract base58 encoded part
        encoded_part = did[9:]  # Remove "did:key:z"
        
        try:
            # Decode base58
            decoded = base58.b58decode(encoded_part)
            
            # Remove multicodec prefix (first 2 bytes)
            public_key_bytes = decoded[2:]
            
            # Load public key from compressed point
            from cryptography.hazmat.primitives.asymmetric import ec
            from cryptography.hazmat.backends import default_backend
            
            public_key = ec.EllipticCurvePublicKey.from_encoded_point(
                ec.SECP256R1(),
                public_key_bytes
            )
            
            return public_key
            
        except Exception as e:
            raise ValueError(f"Failed to resolve DID: {str(e)}")
    
    @staticmethod
    def did_to_did_document(did: str, public_key_pem: str):
        """
        Generate DID Document from DID
        """
        return {
            "@context": [
                "https://www.w3.org/ns/did/v1",
                "https://w3id.org/security/suites/jws-2020/v1"
            ],
            "id": did,
            "verificationMethod": [{
                "id": f"{did}#key-1",
                "type": "EcdsaSecp256r1VerificationKey2019",
                "controller": did,
                "publicKeyPem": public_key_pem
            }],
            "authentication": [f"{did}#key-1"],
            "assertionMethod": [f"{did}#key-1"]
        }
    
    @staticmethod
    def extract_user_id_from_did(did: str) -> str:
        """
        Extract short user ID from DID for display purposes
        Returns last 8 characters of the encoded part
        """
        if did.startswith("did:key:z"):
            encoded = did[9:]
            return f"user_{encoded[-8:]}"
        return did

def resolve_did_key(did: str) -> dict:
    """
    Resolve did:key to DID Document
    
    For did:key method, the public key is embedded in the DID itself,
    so no external lookup is needed.
    
    Args:
        did: DID in format did:key:z...
        
    Returns:
        DID Document in W3C format
    """
    if not did.startswith("did:key:z"):
        raise ValueError("Invalid did:key format. Must start with 'did:key:z'")
    
    # Extract the identifier (base58 encoded public key)
    identifier = did[9:]  # Remove "did:key:z"
    
    # Create DID Document
    # For did:key, we use publicKeyMultibase instead of publicKeyPem
    # since the key is embedded in the DID
    did_document = {
        "@context": [
            "https://www.w3.org/ns/did/v1",
            "https://w3id.org/security/suites/jws-2020/v1"
        ],
        "id": did,
        "verificationMethod": [{
            "id": f"{did}#key-1",
            "type": "EcdsaSecp256r1VerificationKey2019",
            "controller": did,
            "publicKeyMultibase": f"z{identifier}"
        }],
        "authentication": [f"{did}#key-1"],
        "assertionMethod": [f"{did}#key-1"]
    }
    
    return did_document

# Convenience function for auth module
def resolve_did_to_public_key(did: str) -> str:
    """Resolve DID to public key PEM (for auth module)"""
    from app.database import SessionLocal
    from app.models import User, Merchant, Agent
    
    db = SessionLocal()
    try:
        # Try to find in database first
        entity = db.query(User).filter(User.did == did).first()
        if not entity:
            entity = db.query(Merchant).filter(Merchant.did == did).first()
        if not entity:
            entity = db.query(Agent).filter(Agent.did == did).first()
        
        if entity and entity.public_key:
            return entity.public_key
        
        raise ValueError(f"DID not found: {did}")
    finally:
        db.close()
