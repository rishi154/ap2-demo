"""Payment credential management endpoints"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.credential_service import store_credential, get_credential

router = APIRouter()

class CredentialRegistration(BaseModel):
    user_did: str
    card_number: str
    expiry_month: str
    expiry_year: str
    cvv: str

@router.post("/register")
async def register_credential(cred: CredentialRegistration):
    """Register payment credential (tokenize card)"""
    
    # Validate card number (basic check)
    if not cred.card_number.isdigit() or len(cred.card_number) < 13:
        raise HTTPException(400, "Invalid card number")
    
    # Store credential (tokenized)
    result = store_credential(
        cred.user_did,
        cred.card_number,
        cred.expiry_month,
        cred.expiry_year
    )
    
    # Never return full card number
    return {
        "credential_ref": result['credential_ref'],
        "last_four": result['last_four'],
        "network": result['network'],
        "status": "registered"
    }

@router.get("/{credential_ref}")
async def get_credential_info(credential_ref: str, user_did: str):
    """Get credential info (verify ownership)"""
    
    cred = get_credential(credential_ref, user_did)
    
    return {
        "credential_ref": cred['credential_ref'],
        "network": cred['network'],
        "last_four": cred['last_four']
    }
