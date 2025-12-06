"""Verifiable Credentials API Endpoints"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any
from datetime import datetime
from app.services.vc_service import VCService
from app.database import get_db_session
from app.models import VerifiableCredential, Agent
from app.crypto_utils import KeyManager
from app.agent.agent_key_loader import load_agent_keys
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

class IssueCredentialRequest(BaseModel):
    subject_did: str
    credential_type: str
    claims: Dict[str, Any]
    expiration_days: int = 365

@router.post("/credentials/issue")
async def issue_credential(request: IssueCredentialRequest):
    """Issue a Verifiable Credential (System only)"""
    
    try:
        # Load system agent keys (issuer)
        system_keys = load_agent_keys("system_shopping_agent")
        
        # Issue credential
        credential = VCService.issue_credential(
            issuer_did=system_keys["agent_did"],
            issuer_private_key=system_keys["private_key"],
            subject_did=request.subject_did,
            credential_type=request.credential_type,
            claims=request.claims,
            expiration_days=request.expiration_days
        )
        
        # Store in database
        session = get_db_session()
        try:
            db_credential = VerifiableCredential(
                credential_id=credential["id"],
                issuer_did=credential["issuer"],
                subject_did=credential["credentialSubject"]["id"],
                credential_type=request.credential_type,
                credential_data=credential,
                expires_at=datetime.fromisoformat(credential["expirationDate"].replace("Z", ""))
            )
            session.add(db_credential)
            session.commit()
            
            logger.info(f"[VC API] Issued and stored credential: {credential['id']}")
            return credential
        finally:
            session.close()
            
    except Exception as e:
        logger.error(f"[VC API] Failed to issue credential: {e}")
        raise HTTPException(500, f"Failed to issue credential: {str(e)}")

@router.post("/credentials/verify")
async def verify_credential(credential: Dict[str, Any]):
    """Verify a Verifiable Credential"""
    
    try:
        # Get issuer's public key
        issuer_did = credential.get("issuer")
        
        session = get_db_session()
        try:
            # Find issuer (agent)
            issuer = session.query(Agent).filter_by(did=issuer_did).first()
            
            if not issuer:
                raise HTTPException(404, "Issuer not found")
            
            # Load public key
            public_key = KeyManager.load_public_key(issuer.public_key)
            
            # Verify
            is_valid = VCService.verify_credential(credential, public_key)
            
            return {
                "valid": is_valid,
                "credential_id": credential.get("id"),
                "issuer": issuer_did,
                "subject": credential.get("credentialSubject", {}).get("id"),
                "type": credential.get("type")
            }
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[VC API] Verification error: {e}")
        raise HTTPException(500, f"Verification failed: {str(e)}")

@router.get("/credentials/{subject_did:path}")
async def get_credentials(subject_did: str):
    """Get all credentials for a subject"""
    
    session = get_db_session()
    try:
        credentials = session.query(VerifiableCredential).filter_by(
            subject_did=subject_did,
            revoked=False
        ).all()
        
        return {
            "subject_did": subject_did,
            "count": len(credentials),
            "credentials": [c.credential_data for c in credentials]
        }
    finally:
        session.close()
