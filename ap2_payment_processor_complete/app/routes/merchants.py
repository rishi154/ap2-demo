"""Merchant registration and management endpoints"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.models import Merchant, VerifiableCredential
from app.database import get_db_session
from app.crypto_utils import KeyManager
from app.did_utils import DIDManager
from app.auth import DIDAuth
from app.services.vc_service import VCService
from app.services.entity_vc_service import EntityVCService
from app.services.trust_registry import TrustRegistry
from app.agent.agent_key_loader import load_agent_keys
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

class MerchantRegistration(BaseModel):
    merchant_id: str
    business_name: str = None

class MerchantAction(BaseModel):
    merchant_did: str
    action: str
    data: dict
    signature: Optional[str] = None

@router.post("/generate-keys")
async def generate_merchant_keys(merchant_id: str, business_name: str = None):
    """Generate ECDSA key pair, DID, and register merchant"""
    
    session = get_db_session()
    try:
        # Check if merchant already exists
        existing = session.query(Merchant).filter_by(merchant_id=merchant_id).first()
        if existing:
            raise HTTPException(409, "Merchant already registered")
        
        # Generate key pair
        private_key, public_key = KeyManager.generate_key_pair()
        
        # Serialize keys
        private_key_pem = KeyManager.serialize_private_key(private_key)
        public_key_pem = KeyManager.serialize_public_key(public_key)
        
        # Generate DID from public key
        did = DIDManager.generate_did_from_public_key(public_key)
        
        # Generate DID Document
        did_document = DIDManager.did_to_did_document(did, public_key_pem)
        
        # Register merchant with DID
        new_merchant = Merchant(
            did=did,
            merchant_id=merchant_id,
            business_name=business_name,
            public_key=public_key_pem,
            did_document=did_document
        )
        session.add(new_merchant)
        session.commit()
        
        # Issue MerchantCredential from trusted authority
        merchant_vc = None
        try:
            # Issue MerchantCredential (uses mock authority DID internally)
            merchant_vc = EntityVCService.issue_merchant_credential(
                merchant_did=did,
                business_name=business_name or merchant_id,
                registration_number=f"BRN-{merchant_id}-2024"
            )
            
            # Store credential
            EntityVCService.store_entity_credential(merchant_vc, session)
            logger.info(f"[MERCHANT] ✓ Issued MerchantCredential for {merchant_id}")
            
        except Exception as e:
            logger.warning(f"[MERCHANT] Failed to issue VC: {e}")
            # Don't fail registration if VC issuance fails
        
        return {
            "did": did,
            "merchant_id": merchant_id,
            "business_name": business_name,
            "private_key": private_key_pem,
            "public_key": public_key_pem,
            "did_document": did_document,
            "credential": merchant_vc,
            "status": "registered",
            "warning": "Save private key securely. It will not be stored on server."
        }
    finally:
        session.close()

@router.post("/action")
async def merchant_action(request: MerchantAction):
    """Authenticated merchant action (e.g., update inventory, pricing)"""
    
    # Authenticate merchant DID
    action_data = {"merchant_did": request.merchant_did, "action": request.action, "data": request.data}
    DIDAuth.authenticate_request(request.merchant_did, action_data, request.signature, entity_type="merchant")
    
    # Process action (authenticated!)
    return {
        "status": "success",
        "merchant_did": request.merchant_did,
        "action": request.action,
        "message": f"Merchant {request.merchant_did[:30]}... authenticated and action processed"
    }

@router.get("/{merchant_id}")
async def get_merchant(merchant_id: str):
    """Get merchant information by merchant_id or DID"""
    
    session = get_db_session()
    try:
        # Try to find by merchant_id first, then by DID
        merchant = session.query(Merchant).filter_by(merchant_id=merchant_id).first()
        if not merchant:
            merchant = session.query(Merchant).filter_by(did=merchant_id).first()
        
        if not merchant:
            raise HTTPException(404, "Merchant not found")
        
        return {
            "did": merchant.did,
            "merchant_id": merchant.merchant_id,
            "business_name": merchant.business_name,
            "public_key": merchant.public_key,
            "did_document": merchant.did_document,
            "created_at": merchant.created_at.isoformat()
        }
    finally:
        session.close()

@router.get("/resolve/{did:path}")
async def resolve_merchant_did(did: str):
    """Resolve merchant DID to DID Document"""
    
    session = get_db_session()
    try:
        merchant = session.query(Merchant).filter_by(did=did).first()
        if not merchant:
            raise HTTPException(404, "Merchant DID not found")
        
        return merchant.did_document
    finally:
        session.close()

@router.get("/")
async def list_merchants():
    """List all registered merchants"""
    
    session = get_db_session()
    try:
        merchants = session.query(Merchant).all()
        return {
            "merchants": [{
                "did": merchant.did,
                "merchant_id": merchant.merchant_id,
                "business_name": merchant.business_name,
                "created_at": merchant.created_at.isoformat()
            } for merchant in merchants]
        }
    finally:
        session.close()
