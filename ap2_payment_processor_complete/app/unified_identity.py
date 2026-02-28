"""Unified DID/VC Interface - Switch between local and Entra implementations"""
from typing import Dict, List, Optional, Literal
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class UnifiedDIDManager:
    """Unified interface for DID management"""
    
    def __init__(self, provider: Literal["local", "entra"] = "local"):
        self.provider = provider
        
        if provider == "entra":
            from app.entra_did_manager import EntraDIDManager
            self.manager = EntraDIDManager(
                tenant_id=settings.ENTRA_TENANT_ID,
                client_id=settings.ENTRA_CLIENT_ID,
                client_secret=settings.ENTRA_CLIENT_SECRET,
                verifier_did=settings.ENTRA_VERIFIER_DID
            )
        else:
            from app.did_utils import DIDManager
            self.manager = DIDManager()
    
    async def create_did(self, entity_type: str, entity_id: str, public_key=None) -> Dict:
        """Create DID (provider-agnostic)"""
        if self.provider == "entra":
            return await self.manager.create_did(entity_type, entity_id)
        else:
            # Local did:key implementation
            did = self.manager.generate_did_from_public_key(public_key)
            from app.crypto_utils import KeyManager
            public_key_pem = KeyManager.serialize_public_key(public_key)
            did_document = self.manager.did_to_did_document(did, public_key_pem)
            
            return {
                "did": did,
                "did_document": did_document,
                "method": "did:key"
            }
    
    async def resolve_did(self, did: str) -> Dict:
        """Resolve DID to DID Document"""
        if self.provider == "entra":
            return await self.manager.resolve_did(did)
        else:
            from app.did_utils import resolve_did_key
            return resolve_did_key(did)
    
    async def get_public_key(self, did: str) -> str:
        """Get public key from DID"""
        if self.provider == "entra":
            return await self.manager.get_public_key_from_did(did)
        else:
            from app.did_utils import resolve_did_to_public_key
            return resolve_did_to_public_key(did)


class UnifiedVCService:
    """Unified interface for Verifiable Credentials"""
    
    def __init__(self, provider: Literal["local", "entra"] = "local"):
        self.provider = provider
        
        if provider == "entra":
            from app.entra_vc_service import EntraVCService
            self.service = EntraVCService(
                tenant_id=settings.ENTRA_TENANT_ID,
                client_id=settings.ENTRA_CLIENT_ID,
                client_secret=settings.ENTRA_CLIENT_SECRET,
                issuer_did=settings.ENTRA_ISSUER_DID,
                verifier_did=settings.ENTRA_VERIFIER_DID,
                api_endpoint=settings.ENTRA_API_ENDPOINT
            )
        else:
            self.service = None  # Local implementation uses database directly
    
    async def issue_agent_capability_credential(self,
                                               agent_did: str,
                                               agent_type: str,
                                               capabilities: List[str]) -> Dict:
        """Issue AgentCapabilityCredential"""
        if self.provider == "entra":
            return await self.service.issue_agent_capability_credential(
                agent_did, agent_type, capabilities
            )
        else:
            # Local implementation - store in database
            from app.database import SessionLocal
            from app.models import VerifiableCredential
            from datetime import datetime, timedelta
            import secrets
            
            credential_id = f"vc_{secrets.token_hex(8)}"
            
            db = SessionLocal()
            try:
                vc = VerifiableCredential(
                    credential_id=credential_id,
                    issuer_did="did:key:system_issuer",
                    subject_did=agent_did,
                    credential_type="AgentCapabilityCredential",
                    credential_data={
                        "agentType": agent_type,
                        "capabilities": capabilities
                    },
                    issued_at=datetime.utcnow(),
                    expires_at=datetime.utcnow() + timedelta(days=365),
                    revoked=False
                )
                db.add(vc)
                db.commit()
                
                return {
                    "credential_id": credential_id,
                    "subject_did": agent_did,
                    "credential_type": "AgentCapabilityCredential"
                }
            finally:
                db.close()
    
    async def issue_payment_authorization_credential(self,
                                                    user_did: str,
                                                    agent_did: str,
                                                    max_amount: float,
                                                    allowed_merchants: List[str],
                                                    valid_days: int = 90) -> Dict:
        """Issue PaymentAuthorizationCredential"""
        if self.provider == "entra":
            return await self.service.issue_payment_authorization_credential(
                user_did, agent_did, max_amount, allowed_merchants, valid_days
            )
        else:
            # Local implementation
            from app.database import SessionLocal
            from app.models import VerifiableCredential
            from datetime import datetime, timedelta
            import secrets
            
            credential_id = f"vc_{secrets.token_hex(8)}"
            
            db = SessionLocal()
            try:
                vc = VerifiableCredential(
                    credential_id=credential_id,
                    issuer_did=user_did,
                    subject_did=agent_did,
                    credential_type="PaymentAuthorizationCredential",
                    credential_data={
                        "paymentScope": {
                            "maxAmount": max_amount,
                            "allowedMerchants": allowed_merchants,
                            "currency": "USD"
                        }
                    },
                    issued_at=datetime.utcnow(),
                    expires_at=datetime.utcnow() + timedelta(days=valid_days),
                    revoked=False
                )
                db.add(vc)
                db.commit()
                
                return {
                    "credential_id": credential_id,
                    "subject_did": agent_did,
                    "credential_type": "PaymentAuthorizationCredential"
                }
            finally:
                db.close()
    
    async def verify_credential(self, credential_id: str) -> bool:
        """Verify credential is valid"""
        if self.provider == "entra":
            result = await self.service.check_verification_status(credential_id)
            return result.get("status") == "verified"
        else:
            # Local implementation
            from app.database import SessionLocal
            from app.models import VerifiableCredential
            from datetime import datetime
            
            db = SessionLocal()
            try:
                vc = db.query(VerifiableCredential).filter_by(
                    credential_id=credential_id
                ).first()
                
                if not vc:
                    return False
                
                if vc.revoked:
                    return False
                
                if vc.expires_at and vc.expires_at < datetime.utcnow():
                    return False
                
                return True
            finally:
                db.close()


# Factory functions
def get_did_manager(provider: Optional[str] = None) -> UnifiedDIDManager:
    """Get DID manager based on configuration"""
    provider = provider or getattr(settings, "DID_PROVIDER", "local")
    return UnifiedDIDManager(provider=provider)


def get_vc_service(provider: Optional[str] = None) -> UnifiedVCService:
    """Get VC service based on configuration"""
    provider = provider or getattr(settings, "VC_PROVIDER", "local")
    return UnifiedVCService(provider=provider)
