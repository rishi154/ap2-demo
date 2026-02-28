"""Simple key encryption/decryption for agent keys"""
from cryptography.fernet import Fernet
import os

# Fixed encryption key for development (in production, use AWS KMS or similar)
# This is a valid Fernet key (32 bytes, base64url encoded)
DEFAULT_KEY = "Co4A0m9Pn1zDU4qzyQ0RTwbaSM-Wuft1C-fqgJ4RFb8="
ENCRYPTION_KEY = os.getenv("KEY_ENCRYPTION_KEY", DEFAULT_KEY)

def get_fernet():
    """Get Fernet cipher"""
    return Fernet(ENCRYPTION_KEY.encode() if isinstance(ENCRYPTION_KEY, str) else ENCRYPTION_KEY)

def encrypt_private_key(private_key_pem: str) -> str:
    """Encrypt private key for storage"""
    f = get_fernet()
    encrypted = f.encrypt(private_key_pem.encode())
    return encrypted.decode()

def decrypt_private_key(encrypted_key: str) -> str:
    """Decrypt private key for use"""
    f = get_fernet()
    decrypted = f.decrypt(encrypted_key.encode())
    return decrypted.decode()
