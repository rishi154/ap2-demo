"""Cryptographic Utilities - ECDSA P-256"""
import json
import hashlib
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend
from typing import Tuple, Any


class CryptoUtils:
    """ECDSA P-256 cryptographic operations"""
    
    @staticmethod
    def generate_key_pair() -> Tuple[Any, Any]:
        """
        Generate ECDSA P-256 key pair
        
        Returns:
            Tuple of (private_key, public_key)
        """
        private_key = ec.generate_private_key(ec.SECP256R1(), default_backend())
        public_key = private_key.public_key()
        return private_key, public_key
    
    @staticmethod
    def sign_data(data: dict, private_key) -> str:
        """
        Sign data with ECDSA P-256
        
        Args:
            data: Dictionary to sign
            private_key: ECDSA private key
            
        Returns:
            Hex-encoded signature
        """
        # Create canonical JSON
        json_string = json.dumps(data, sort_keys=True)
        data_hash = hashlib.sha256(json_string.encode()).digest()
        
        # Sign
        signature = private_key.sign(
            data_hash,
            ec.ECDSA(hashes.SHA256())
        )
        
        return signature.hex()
    
    @staticmethod
    def verify_signature(data: dict, signature_hex: str, public_key) -> bool:
        """
        Verify ECDSA signature
        
        Args:
            data: Dictionary that was signed
            signature_hex: Hex-encoded signature
            public_key: ECDSA public key
            
        Returns:
            True if valid, False otherwise
        """
        try:
            # Create canonical JSON
            json_string = json.dumps(data, sort_keys=True)
            data_hash = hashlib.sha256(json_string.encode()).digest()
            
            # Decode signature
            signature_bytes = bytes.fromhex(signature_hex)
            
            # Verify
            public_key.verify(
                signature_bytes,
                data_hash,
                ec.ECDSA(hashes.SHA256())
            )
            
            return True
            
        except Exception:
            return False
    
    @staticmethod
    def serialize_private_key(private_key) -> str:
        """Serialize private key to PEM format"""
        return private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        ).decode('utf-8')
    
    @staticmethod
    def serialize_public_key(public_key) -> str:
        """Serialize public key to PEM format"""
        return public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode('utf-8')
    
    @staticmethod
    def load_private_key(pem_string: str):
        """Load private key from PEM string"""
        return serialization.load_pem_private_key(
            pem_string.encode('utf-8'),
            password=None,
            backend=default_backend()
        )
    
    @staticmethod
    def load_public_key(pem_string: str):
        """Load public key from PEM string"""
        return serialization.load_pem_public_key(
            pem_string.encode('utf-8'),
            backend=default_backend()
        )
