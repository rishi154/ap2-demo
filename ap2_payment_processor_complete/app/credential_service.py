"""Payment credential management service"""
from app.database import SessionLocal
from app.models import User
import hashlib
import secrets

def tokenize_card(card_number: str) -> str:
    """Tokenize card number (simple hash-based tokenization)"""
    # In production, use payment gateway tokenization
    salt = secrets.token_hex(8)
    token = hashlib.sha256(f"{card_number}{salt}".encode()).hexdigest()
    return f"tok_{token[:32]}"

def get_last_four(card_number: str) -> str:
    """Get last 4 digits"""
    return card_number[-4:]

def identify_network(card_number: str) -> str:
    """Identify card network from BIN"""
    if card_number.startswith('4'):
        return 'VISA'
    elif card_number.startswith(('51', '52', '53', '54', '55')):
        return 'Mastercard'
    elif card_number.startswith(('34', '37')):
        return 'Amex'
    else:
        return 'Unknown'

def store_credential(user_did: str, card_number: str, expiry_month: str, expiry_year: str):
    """Store payment credential securely"""
    # Tokenize card
    token = tokenize_card(card_number)
    last_four = get_last_four(card_number)
    network = identify_network(card_number)
    
    # In production: store in separate secure database with encryption
    # For POC: return credential reference
    credential_ref = f"cred_{secrets.token_hex(8)}"
    
    return {
        "credential_ref": credential_ref,
        "token": token,
        "last_four": last_four,
        "network": network,
        "user_did": user_did
    }

def get_credential(credential_ref: str, user_did: str):
    """Retrieve credential (verify ownership)"""
    # In production: query secure credential database
    # For POC: return mock credential
    return {
        "credential_ref": credential_ref,
        "network": "VISA",
        "last_four": "1111",
        "user_did": user_did
    }
