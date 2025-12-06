"""VC Delegation - Users submit pre-signed VCs to agents"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict
from app.database import get_db_session
from app.models import VerifiableCredential, User, Agent
from app.services.vc_service import VCService
from app.crypto_utils import KeyManager
from datetime import datetime
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

class VCSubmission(BaseModel):
    vc: Dict
    agent_did: str

@router.post("/submit-vc")
async def submit_vc(submission: VCSubmission):
    """
    User submits pre-signed VC to authorize agent
    
    Flow:
    1. User creates VC in their wallet (with their private key)
    2. User signs VC
    3. User submits VC to this endpoint
    4. Server verifies VC and stores it
    5. Agent can now use VC for payments
    """
    vc = submission.vc
    agent_did = submission.agent_did
    
    session = get_db_session()
    try:
        # Extract issuer (user) and subject (agent)
        issuer_did = vc.get("issuer")
        credential_subject = vc.get("credentialSubject", {})
        subject_did = credential_subject.get("id")
        
        if not issuer_did or not subject_did:
            raise HTTPException(400, "Invalid VC: missing issuer or subject")
        
        if subject_did != agent_did:
            raise HTTPException(400, f"VC subject {subject_did} doesn't match agent {agent_did}")
        
        # Verify user exists
        user = session.query(User).filter_by(did=issuer_did).first()
        if not user:
            raise HTTPException(404, f"User {issuer_did} not found")
        
        # Verify agent exists
        agent = session.query(Agent).filter_by(did=agent_did).first()
        if not agent:
            raise HTTPException(404, f"Agent {agent_did} not found")
        
        # Verify agent is certified before allowing authorization
        from app.services.agent_verification import AgentVerification
        
        is_certified, cert_error = AgentVerification.verify_agent_certified(agent_did)
        if not is_certified:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot authorize uncertified agent: {cert_error}"
            )
        
        logger.info(f"✓ Agent {agent_did[:30]}... is certified")
        
        # Verify VC signature
        user_public_key = KeyManager.load_public_key(user.public_key)
        is_valid = VCService.verify_credential(vc, user_public_key, check_revocation=False)
        
        if not is_valid:
            raise HTTPException(400, "VC signature verification failed")
        
        logger.info(f"✓ VC verified: {vc['id']}")
        
        # Store VC
        vc_record = VerifiableCredential(
            credential_id=vc['id'],
            issuer_did=issuer_did,
            subject_did=subject_did,
            credential_type=vc['type'][1] if len(vc['type']) > 1 else vc['type'][0],
            credential_data=vc,
            expires_at=datetime.fromisoformat(vc['expirationDate'].replace('Z', '')) if 'expirationDate' in vc else None,
            revoked=False
        )
        
        session.add(vc_record)
        session.commit()
        
        logger.info(f"✓ VC stored: {vc['id']} from {issuer_did[:30]}... to {subject_did[:30]}...")
        
        return {
            "status": "success",
            "message": "VC accepted and stored",
            "vc_id": vc['id'],
            "issuer": issuer_did,
            "subject": subject_did,
            "scope": credential_subject.get("paymentScope", {})
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"VC submission failed: {e}")
        raise HTTPException(500, f"VC submission failed: {str(e)}")
    finally:
        session.close()

@router.get("/agent-vcs/{agent_did}")
async def get_agent_vcs(agent_did: str):
    """Get all VCs issued to an agent"""
    session = get_db_session()
    try:
        vcs = session.query(VerifiableCredential).filter_by(
            subject_did=agent_did,
            revoked=False
        ).all()
        
        return {
            "agent_did": agent_did,
            "vc_count": len(vcs),
            "vcs": [{
                "vc_id": vc.credential_id,
                "issuer": vc.issuer_did,
                "type": vc.credential_type,
                "issued_at": vc.issued_at.isoformat(),
                "expires_at": vc.expires_at.isoformat() if vc.expires_at else None,
                "scope": vc.credential_data.get("credentialSubject", {}).get("paymentScope", {})
            } for vc in vcs]
        }
    finally:
        session.close()
