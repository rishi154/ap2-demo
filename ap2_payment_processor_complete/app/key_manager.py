"""Simple key encryption/decryption for agent keys"""
from cryptography.fernet import Fernet
import os
import base64

# Simple encryption key (in production, use AWS KMS or similar)
ENCRYPTION_KEY = os.getenv("KEY_ENCRYPTION_KEY", Fernet.generate_key().decode())

def get_fernet():
    """Get Fernet cipher"""
    key = ENCRYPTION_KEY.encode() if isinstance(ENCRYPTION_KEY, str) else ENCRYPTION_KEY
    # Ensure key is proper length
    if len(key) != 44:
        key = base64.urlsafe_b64encode(key.ljust(32)[:32])
    return Fernet(key)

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
