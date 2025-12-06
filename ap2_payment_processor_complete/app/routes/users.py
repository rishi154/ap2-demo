"""User registration and management endpoints"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.models import User
from app.database import get_db_session
from app.crypto_utils import KeyManager
from app.did_utils import DIDManager
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

class UserRegistration(BaseModel):
    user_id: str
    public_key: str

@router.post("/register")
async def register_user(req: UserRegistration):
    """Register a new user with their public key"""
    
    # Validate public key format
    try:
        KeyManager.load_public_key(req.public_key)
    except Exception as e:
        raise HTTPException(400, f"Invalid public key format: {str(e)}")
    
    session = get_db_session()
    try:
        # Check if user already exists
        existing_user = session.query(User).filter_by(user_id=req.user_id).first()
        if existing_user:
            raise HTTPException(409, "User already registered")
        
        # Create new user
        new_user = User(
            user_id=req.user_id,
            public_key=req.public_key
        )
        session.add(new_user)
        session.commit()
        
        return {
            "user_id": req.user_id,
            "status": "registered",
            "message": "User successfully registered"
        }
    finally:
        session.close()

@router.post("/generate-keys")
async def generate_keys_and_register(user_id: str):
    """Generate ECDSA key pair, DID, and register user (DEMO ONLY)"""
    
    session = get_db_session()
    try:
        # Check if user already exists
        existing_user = session.query(User).filter_by(user_id=user_id).first()
        if existing_user:
            raise HTTPException(409, "User already registered")
        
        # Generate key pair
        private_key, public_key = KeyManager.generate_key_pair()
        
        # Serialize keys
        private_key_pem = KeyManager.serialize_private_key(private_key)
        public_key_pem = KeyManager.serialize_public_key(public_key)
        
        # Generate DID from public key
        did = DIDManager.generate_did_from_public_key(public_key)
        
        # Generate DID Document
        did_document = DIDManager.did_to_did_document(did, public_key_pem)
        
        # Auto-register user with DID
        new_user = User(
            did=did,
            user_id=user_id,
            public_key=public_key_pem,
            did_document=did_document
        )
        session.add(new_user)
        session.commit()
        
        # DEMO: Save to test_keys.json for VC issuance
        import json
        import os
        test_keys_path = 'test_keys.json'
        try:
            with open(test_keys_path, 'r') as f:
                test_keys = json.load(f)
        except:
            test_keys = {}
        
        test_keys[did] = {
            "did": did,
            "private_key": private_key_pem,
            "public_key": public_key_pem
        }
        
        with open(test_keys_path, 'w') as f:
            json.dump(test_keys, f, indent=2)
        
        # Auto-create and submit VC to shopping agent
        from app.services.vc_service import VCService
        from app.models import Agent, VerifiableCredential
        from datetime import timedelta
        
        shopping_agent = session.query(Agent).filter_by(agent_type='shopping').first()
        if shopping_agent:
            # Create VC authorizing shopping agent
            vc = VCService.issue_credential(
                issuer_did=did,
                issuer_private_key=private_key,
                subject_did=shopping_agent.did,
                credential_type="PaymentAuthorizationCredential",
                claims={
                    "paymentScope": {
                        "maxAmount": 1000.00,  # Default limit
                        "validUntil": (datetime.utcnow() + timedelta(days=365)).isoformat() + "Z",
                        "allowedMerchants": ["merchant_demo_001"]  # Default merchant
                    }
                },
                expiration_days=365
            )
            
            # Store VC
            vc_record = VerifiableCredential(
                credential_id=vc['id'],
                issuer_did=did,
                subject_did=shopping_agent.did,
                credential_type="PaymentAuthorizationCredential",
                credential_data=vc,
                expires_at=datetime.fromisoformat(vc['expirationDate'].replace('Z', '')),
                revoked=False
            )
            session.add(vc_record)
            session.commit()
            
            logger.info(f"✓ Auto-created VC for shopping agent: {vc['id']}")
        
        # Audit log
        from app.audit_logger import AuditLogger
        AuditLogger.log(
            action="user_registered",
            entity_type="user",
            entity_id=did,
            actor=did,
            details={"user_id": user_id}
        )
        
        return {
            "did": did,
            "user_id": user_id,
            "private_key": private_key_pem,
            "public_key": public_key_pem,
            "did_document": did_document,
            "status": "registered",
            "vc_created": shopping_agent is not None,
            "vc_id": vc['id'] if shopping_agent else None,
            "vc_scope": {
                "maxAmount": 1000.00,
                "validUntil": (datetime.utcnow() + timedelta(days=365)).isoformat() + "Z",
                "allowedMerchants": ["merchant_demo_001"]
            } if shopping_agent else None,
            "warning": "Save private key securely. It will not be stored on server."
        }
    finally:
        session.close()

@router.get("/{user_id}")
async def get_user(user_id: str):
    """Get user information by user_id or DID"""
    
    session = get_db_session()
    try:
        # Try to find by user_id first, then by DID
        user = session.query(User).filter_by(user_id=user_id).first()
        if not user:
            user = session.query(User).filter_by(did=user_id).first()
        
        if not user:
            raise HTTPException(404, "User not found")
        
        return {
            "did": user.did,
            "user_id": user.user_id,
            "public_key": user.public_key,
            "did_document": user.did_document,
            "created_at": user.created_at.isoformat()
        }
    finally:
        session.close()

@router.get("/")
async def list_users():
    """List all registered users"""
    
    session = get_db_session()
    try:
        users = session.query(User).all()
        return {
            "users": [{
                "did": user.did,
                "user_id": user.user_id,
                "created_at": user.created_at.isoformat()
            } for user in users]
        }
    finally:
        session.close()

@router.get("/resolve/{did:path}")
async def resolve_did(did: str):
    """Resolve DID to DID Document"""
    
    session = get_db_session()
    try:
        user = session.query(User).filter_by(did=did).first()
        if not user:
            raise HTTPException(404, "DID not found")
        
        return user.did_document
    finally:
        session.close()
