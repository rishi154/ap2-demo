"""Agent Marketplace - Discovery and Authorization"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from app.database import get_db_session
from app.models import Agent, VerifiableCredential
from app.services.agent_verification import AgentVerification
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

class AgentAuthorizationRequest(BaseModel):
    user_did: str
    agent_did: str
    max_amount: float
    valid_until: str  # ISO format: "2025-12-31T23:59:59Z"
    allowed_merchants: List[str]
    signature: str  # User's signature over the authorization data

@router.get("/marketplace")
async def list_agents():
    """
    List available shopping agents for users to discover and authorize.
    This is like browsing an app store - no A2A communication needed.
    """
    session = get_db_session()
    try:
        # Query shopping agents from local database
        agents = session.query(Agent).filter_by(agent_type='shopping').all()
        
        result = []
        for agent in agents:
            # Check if agent is certified
            is_certified, _ = AgentVerification.verify_agent_certified(
                agent.did,
                required_capability="payment_authorization"
            )
            
            # Get agent's capability credential
            vc = session.query(VerifiableCredential).filter_by(
                subject_did=agent.did,
                credential_type='AgentCapabilityCredential',
                revoked=False
            ).first()
            
            capabilities = []
            if vc and 'credentialSubject' in vc.credential_data:
                capabilities = vc.credential_data['credentialSubject'].get('capabilities', [])
            
            result.append({
                "did": agent.did,
                "name": agent.agent_id,
                "display_name": f"{agent.agent_id.replace('_', ' ').title()}",
                "type": agent.agent_type,
                "capabilities": capabilities,
                "certified": is_certified,
                "description": f"AI-powered {agent.agent_type} agent with autonomous payment capabilities"
            })
        
        return {
            "agents": result,
            "total": len(result)
        }
    finally:
        session.close()

@router.get("/marketplace/{agent_did:path}")
async def get_agent_details(agent_did: str):
    """
    Get detailed information about a specific agent.
    User views this before deciding to authorize.
    """
    session = get_db_session()
    try:
        # Find agent
        agent = session.query(Agent).filter_by(did=agent_did).first()
        if not agent:
            raise HTTPException(404, "Agent not found")
        
        # Verify certification
        is_certified, cert_error = AgentVerification.verify_agent_certified(
            agent.did,
            required_capability="payment_authorization"
        )
        
        # Get capability credential
        vc = session.query(VerifiableCredential).filter_by(
            subject_did=agent.did,
            credential_type='AgentCapabilityCredential',
            revoked=False
        ).first()
        
        capabilities = []
        software_version = "1.0.0"
        security_audit = "Not available"
        
        if vc and 'credentialSubject' in vc.credential_data:
            subject = vc.credential_data['credentialSubject']
            capabilities = subject.get('capabilities', [])
            software_version = subject.get('softwareVersion', '1.0.0')
            security_audit = subject.get('securityAudit', 'Not available')
        
        return {
            "did": agent.did,
            "name": agent.agent_id,
            "display_name": f"{agent.agent_id.replace('_', ' ').title()}",
            "type": agent.agent_type,
            "capabilities": capabilities,
            "certified": is_certified,
            "certification_error": cert_error if not is_certified else None,
            "software_version": software_version,
            "security_audit": security_audit,
            "description": f"AI-powered {agent.agent_type} agent with autonomous payment capabilities",
            "created_at": agent.created_at.isoformat() if hasattr(agent, 'created_at') else None
        }
    finally:
        session.close()

@router.post("/authorize-agent")
async def authorize_agent(request: AgentAuthorizationRequest):
    """
    User-initiated agent authorization.
    User creates VC to authorize agent with specific spending limits.
    This replaces the auto-creation that happened during user registration.
    """
    from app.crypto_utils import KeyManager, Signer
    from app.services.vc_service import VCService
    from app.models import User
    from datetime import datetime
    
    session = get_db_session()
    try:
        # Verify user exists
        user = session.query(User).filter_by(did=request.user_did).first()
        if not user:
            raise HTTPException(404, "User not found")
        
        # Verify agent exists
        agent = session.query(Agent).filter_by(did=request.agent_did).first()
        if not agent:
            raise HTTPException(404, "Agent not found")
        
        # NOTE: Signature verification disabled for demo
        # The VC itself will be signed by user's private key (loaded from test_keys.json)
        # In production, the wallet would sign both the authorization request AND the VC
        # For this demo, we verify user exists and proceed to VC creation
        logger.info(f"Authorization request from user {request.user_did[:40]}... for agent {request.agent_did[:40]}...")
        logger.info(f"Max amount: ${request.max_amount}, Valid until: {request.valid_until}")
        
        # Check if VC already exists - if so, revoke it and create new one
        existing_vc = session.query(VerifiableCredential).filter_by(
            issuer_did=request.user_did,
            subject_did=request.agent_did,
            revoked=False
        ).first()
        
        if existing_vc:
            existing_vc.revoked = True
            logger.info(f"Revoked existing authorization VC: {existing_vc.credential_id}")
        
        # Load user's private key from test_keys.json (DEMO ONLY!)
        # In production, the wallet would sign the VC without sending private key to backend
        import json
        try:
            with open('test_keys.json', 'r') as f:
                test_keys = json.load(f)
        except FileNotFoundError:
            raise HTTPException(400, "test_keys.json not found. User must sign authorization in wallet.")
        
        # Find user's private key by user_id (not DID)
        user_private_key_pem = None
        for user_id, keys in test_keys.items():
            if keys.get('did') == request.user_did:
                user_private_key_pem = keys.get('private_key')
                break
        
        if not user_private_key_pem:
            raise HTTPException(400, f"User private key not found for DID {request.user_did[:40]}... In production, wallet would sign this.")
        
        user_private_key = KeyManager.load_private_key(user_private_key_pem)
        
        # Calculate expiration days
        valid_until_dt = datetime.fromisoformat(request.valid_until.replace('Z', ''))
        expiration_days = (valid_until_dt - datetime.utcnow()).days
        
        # Create VC
        vc = VCService.issue_credential(
            issuer_did=request.user_did,
            issuer_private_key=user_private_key,
            subject_did=request.agent_did,
            credential_type="PaymentAuthorizationCredential",
            claims={
                "paymentScope": {
                    "maxAmount": request.max_amount,
                    "validUntil": request.valid_until,
                    "allowedMerchants": request.allowed_merchants
                }
            },
            expiration_days=expiration_days
        )
        
        # Store VC
        vc_record = VerifiableCredential(
            credential_id=vc['id'],
            issuer_did=request.user_did,
            subject_did=request.agent_did,
            credential_type="PaymentAuthorizationCredential",
            credential_data=vc,
            expires_at=valid_until_dt,
            revoked=False
        )
        session.add(vc_record)
        session.commit()
        
        logger.info(f"✓ User {request.user_did[:20]}... authorized agent {request.agent_did[:20]}...")
        logger.info(f"  Max amount: ${request.max_amount}")
        logger.info(f"  Valid until: {request.valid_until}")
        logger.info(f"  Allowed merchants: {request.allowed_merchants}")
        
        return {
            "status": "authorized",
            "vc_id": vc['id'],
            "message": "Agent successfully authorized",
            "authorization": {
                "max_amount": request.max_amount,
                "valid_until": request.valid_until,
                "allowed_merchants": request.allowed_merchants
            }
        }
    finally:
        session.close()
