"""AI Agent registration and management endpoints"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.models import Agent
from app.database import get_db_session
from app.crypto_utils import KeyManager
from app.did_utils import DIDManager
from app.auth import DIDAuth
from app.services.entity_vc_service import EntityVCService
from app.services.trust_registry import TrustRegistry
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

class AgentRegistration(BaseModel):
    agent_id: str
    agent_type: str  # shopping, merchant, fraud, payment_network

class AgentAction(BaseModel):
    agent_did: str
    action: str
    data: dict
    signature: Optional[str] = None

@router.post("/generate-keys")
async def generate_agent_keys(agent_id: str, agent_type: str, store_private_key: bool = True):
    """Generate ECDSA key pair, DID, and register AI agent"""
    from app.key_manager import encrypt_private_key
    
    valid_types = ["shopping", "merchant", "fraud", "payment_network"]
    if agent_type not in valid_types:
        raise HTTPException(400, f"Invalid agent_type. Must be one of: {valid_types}")
    
    session = get_db_session()
    try:
        # Check if agent already exists
        existing = session.query(Agent).filter_by(agent_id=agent_id).first()
        if existing:
            raise HTTPException(409, "Agent already registered")
        
        # Generate key pair
        private_key, public_key = KeyManager.generate_key_pair()
        
        # Serialize keys
        private_key_pem = KeyManager.serialize_private_key(private_key)
        public_key_pem = KeyManager.serialize_public_key(public_key)
        
        # Generate DID from public key
        did = DIDManager.generate_did_from_public_key(public_key)
        
        # Generate DID Document with agent-specific context
        did_document = DIDManager.did_to_did_document(did, public_key_pem)
        did_document["@context"].append("https://schema.org/")
        did_document["type"] = ["DIDDocument", "AIAgent"]
        did_document["agentType"] = agent_type
        
        # Encrypt private key for storage
        encrypted_private_key = encrypt_private_key(private_key_pem) if store_private_key else None
        
        # Register agent with DID
        new_agent = Agent(
            did=did,
            agent_id=agent_id,
            agent_type=agent_type,
            public_key=public_key_pem,
            private_key_encrypted=encrypted_private_key,
            did_document=did_document
        )
        session.add(new_agent)
        session.commit()
        
        # Issue AgentCapabilityCredential from trusted authority
        agent_vc = None
        try:
            authorities = TrustRegistry.get_mock_authority_keys()
            authority = authorities.get("did:key:z6MkAgentCertAuthority")
            
            if authority:
                capabilities_map = {
                    "shopping": ["product_search", "cart_management", "payment_authorization"],
                    "merchant": ["order_processing", "inventory_management"],
                    "fraud": ["fraud_detection", "risk_assessment"],
                    "payment_network": ["payment_routing", "settlement"]
                }
                
                agent_vc = EntityVCService.issue_agent_capability_credential(
                    issuer_did=authority["actual_did"],
                    issuer_private_key=authority["private_key"],
                    agent_did=did,
                    agent_name=agent_id,
                    capabilities=capabilities_map.get(agent_type, []),
                    software_version="1.0.0",
                    security_audit_status="passed",
                    compliance_certifications=["AP2-Compliant"]
                )
                
                EntityVCService.store_entity_credential(agent_vc, session)
                logger.info(f"[AGENT] ✓ Issued AgentCapabilityCredential for {agent_id}")
        except Exception as e:
            logger.warning(f"[AGENT] Failed to issue VC: {e}")
        
        return {
            "did": did,
            "agent_id": agent_id,
            "agent_type": agent_type,
            "private_key": private_key_pem,
            "public_key": public_key_pem,
            "did_document": did_document,
            "status": "registered",
            "private_key_stored": store_private_key,
            "warning": "Private key encrypted and stored in database for agent use."
        }
    finally:
        session.close()

@router.post("/action")
async def agent_action(request: AgentAction):
    """Authenticated agent action (e.g., process transaction, analyze fraud)"""
    
    # Authenticate agent DID
    action_data = {"agent_did": request.agent_did, "action": request.action, "data": request.data}
    DIDAuth.authenticate_request(request.agent_did, action_data, request.signature, entity_type="agent")
    
    # Process action (authenticated!)
    return {
        "status": "success",
        "agent_did": request.agent_did,
        "action": request.action,
        "message": f"Agent {request.agent_did[:30]}... authenticated and action processed"
    }

@router.get("/{agent_id}")
async def get_agent(agent_id: str):
    """Get agent information by agent_id or DID"""
    
    session = get_db_session()
    try:
        # Try to find by agent_id first, then by DID
        agent = session.query(Agent).filter_by(agent_id=agent_id).first()
        if not agent:
            agent = session.query(Agent).filter_by(did=agent_id).first()
        
        if not agent:
            raise HTTPException(404, "Agent not found")
        
        return {
            "did": agent.did,
            "agent_id": agent.agent_id,
            "agent_type": agent.agent_type,
            "public_key": agent.public_key,
            "did_document": agent.did_document,
            "created_at": agent.created_at.isoformat()
        }
    finally:
        session.close()

@router.get("/")
async def list_agents():
    """List all registered agents"""
    
    session = get_db_session()
    try:
        agents = session.query(Agent).all()
        return {
            "agents": [{
                "did": agent.did,
                "agent_id": agent.agent_id,
                "agent_type": agent.agent_type,
                "created_at": agent.created_at.isoformat()
            } for agent in agents] if agents else []
        }
    finally:
        session.close()

@router.get("/resolve/{did:path}")
async def resolve_agent_did(did: str):
    """Resolve agent DID to DID Document"""
    
    session = get_db_session()
    try:
        agent = session.query(Agent).filter_by(did=did).first()
        if not agent:
            raise HTTPException(404, "Agent DID not found")
        
        return agent.did_document
    finally:
        session.close()
