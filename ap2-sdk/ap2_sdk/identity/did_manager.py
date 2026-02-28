"""DID Manager - Decentralized Identity Management"""
import base58
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.backends import default_backend
from typing import Dict, Any


class DIDManager:
    """Manages Decentralized Identifiers (DIDs) using did:key method"""
    
    @staticmethod
    def generate_did_from_public_key(public_key) -> str:
        """
        Generate did:key from ECDSA P-256 public key
        
        Args:
            public_key: ECDSA public key object
            
        Returns:
            DID string in format: did:key:z<multibase-multicodec-pubkey>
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
    def resolve_did_to_public_key(did: str):
        """
        Resolve did:key to public key object
        
        Args:
            did: DID string (did:key:z...)
            
        Returns:
            ECDSA public key object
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
            public_key = ec.EllipticCurvePublicKey.from_encoded_point(
                ec.SECP256R1(),
                public_key_bytes
            )
            
            return public_key
            
        except Exception as e:
            raise ValueError(f"Failed to resolve DID: {str(e)}")
    
    @staticmethod
    def create_did_document(did: str, public_key_pem: str) -> Dict[str, Any]:
        """
        Generate W3C DID Document from DID
        
        Args:
            did: DID string
            public_key_pem: Public key in PEM format
            
        Returns:
            DID Document dictionary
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
    def extract_short_id(did: str) -> str:
        """
        Extract short identifier from DID for display
        
        Args:
            did: DID string
            
        Returns:
            Short identifier (last 8 chars)
        """
        if did.startswith("did:key:z"):
            encoded = did[9:]
            return f"user_{encoded[-8:]}"
        return did
