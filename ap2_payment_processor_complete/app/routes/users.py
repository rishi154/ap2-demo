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
    """Register a user from a client-generated public key (wallet custody).

    The server derives the did:key from the submitted public key and never sees a
    private key — this is the wallet-custody registration path.
    """
    # Validate public key format
    try:
        public_key = KeyManager.load_public_key(req.public_key)
    except Exception as e:
        raise HTTPException(400, f"Invalid public key format: {str(e)}")

    session = get_db_session()
    try:
        # Check if user already exists
        existing_user = session.query(User).filter_by(user_id=req.user_id).first()
        if existing_user:
            raise HTTPException(409, "User already registered")

        # Derive the did:key from the public key + build the DID document.
        did = DIDManager.generate_did_from_public_key(public_key)
        did_document = DIDManager.did_to_did_document(did, req.public_key)

        new_user = User(
            did=did,
            user_id=req.user_id,
            public_key=req.public_key,
            did_document=did_document,
        )
        session.add(new_user)
        session.commit()

        return {
            "user_id": req.user_id,
            "did": did,
            "did_document": did_document,
            "status": "registered",
            "message": "User registered (wallet custody: the server holds no private key)",
        }
    finally:
        session.close()

@router.post("/generate-keys")
async def generate_keys_and_register(user_id: str):
    """Generate an ECDSA key pair server-side and return the private key (DEV ONLY).

    This violates wallet custody (the server mints/returns the user's private key), so it
    is gated by ALLOW_SERVER_KEYGEN. The wallet flow is: generate keys in the client and
    register the public key via POST /api/v1/users/register.
    """
    from app.config import settings
    if not settings.ALLOW_SERVER_KEYGEN:
        raise HTTPException(
            status_code=403,
            detail="Server-side key generation is disabled (ALLOW_SERVER_KEYGEN=false). "
                   "Generate keys in a client wallet and register the public key via "
                   "POST /api/v1/users/register.",
        )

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
        
        # NOTE: VC is NO LONGER auto-created!
        # Users must explicitly authorize agents via:
        # GET /api/v1/agents/marketplace (discover agents)
        # POST /api/v1/agents/authorize-agent (authorize with custom limits)
        logger.info(f"✓ User registered. Use /api/v1/agents/marketplace to discover and authorize agents.")
        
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
            "message": "User registered successfully. Authorize agents via /api/v1/agents/marketplace",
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
