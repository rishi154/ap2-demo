"""API endpoints for entity credentials (merchants, agents, processors)"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional
import logging
from app.database import get_db_session
from app.models import Merchant, Agent, VerifiableCredential
from app.services.entity_vc_service import EntityVCService
from app.services.trust_registry import TrustRegistry

logger = logging.getLogger(__name__)
router = APIRouter()

# Request models
class IssueMerchantVCRequest(BaseModel):
    merchant_did: str
    business_name: str
    business_registration_number: str
    merchant_category_code: str
    jurisdiction: str
    accepted_payment_methods: List[str]
    issuer_authority: str = "did:key:z6MkBusinessRegistry"

class IssueAgentVCRequest(BaseModel):
    agent_did: str
    agent_name: str
    capabilities: List[str]
    software_version: str
    security_audit_status: str = "passed"
    compliance_certifications: List[str] = []
    issuer_authority: str = "did:key:z6MkAgentCertAuthority"

class IssueProcessorVCRequest(BaseModel):
    processor_did: str
    processor_name: str
    license_number: str
    supported_networks: List[str]
    compliance_certifications: List[str]
    jurisdiction: str
    issuer_authority: str = "did:key:z6MkFinancialRegulator"

@router.post("/api/v1/entity-vc/merchant")
def issue_merchant_vc(request: IssueMerchantVCRequest):
    """Issue a MerchantCredential from a trusted business registry"""
    try:
        # Get mock authority keys
        authorities = TrustRegistry.get_mock_authority_keys()
        
        if request.issuer_authority not in authorities:
            raise HTTPException(status_code=400, detail="Unknown issuer authority")
        
        authority = authorities[request.issuer_authority]
        
        # Issue credential
        credential = EntityVCService.issue_merchant_credential(
            issuer_did=authority["actual_did"],
            issuer_private_key=authority["private_key"],
            merchant_did=request.merchant_did,
            business_name=request.business_name,
            business_registration_number=request.business_registration_number,
            merchant_category_code=request.merchant_category_code,
            jurisdiction=request.jurisdiction,
            accepted_payment_methods=request.accepted_payment_methods
        )
        
        # Store in database
        session = get_db_session()
        try:
            EntityVCService.store_entity_credential(credential, session)
        finally:
            session.close()
        
        return {
            "success": True,
            "credential": credential,
            "issuer": authority["info"]["name"]
        }
        
    except Exception as e:
        logger.error(f"[EntityVC] Failed to issue merchant VC: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/entity-vc/agent")
def issue_agent_vc(request: IssueAgentVCRequest):
    """Issue an AgentCapabilityCredential from a trusted certification authority"""
    try:
        # Get mock authority keys
        authorities = TrustRegistry.get_mock_authority_keys()
        
        if request.issuer_authority not in authorities:
            raise HTTPException(status_code=400, detail="Unknown issuer authority")
        
        authority = authorities[request.issuer_authority]
        
        # Issue credential
        credential = EntityVCService.issue_agent_capability_credential(
            issuer_did=authority["actual_did"],
            issuer_private_key=authority["private_key"],
            agent_did=request.agent_did,
            agent_name=request.agent_name,
            capabilities=request.capabilities,
            software_version=request.software_version,
            security_audit_status=request.security_audit_status,
            compliance_certifications=request.compliance_certifications
        )
        
        # Store in database
        session = get_db_session()
        try:
            EntityVCService.store_entity_credential(credential, session)
        finally:
            session.close()
        
        return {
            "success": True,
            "credential": credential,
            "issuer": authority["info"]["name"]
        }
        
    except Exception as e:
        logger.error(f"[EntityVC] Failed to issue agent VC: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/entity-vc/processor")
def issue_processor_vc(request: IssueProcessorVCRequest):
    """Issue a PaymentProcessorCredential from a financial regulator"""
    try:
        # Get mock authority keys
        authorities = TrustRegistry.get_mock_authority_keys()
        
        if request.issuer_authority not in authorities:
            raise HTTPException(status_code=400, detail="Unknown issuer authority")
        
        authority = authorities[request.issuer_authority]
        
        # Issue credential
        credential = EntityVCService.issue_payment_processor_credential(
            issuer_did=authority["actual_did"],
            issuer_private_key=authority["private_key"],
            processor_did=request.processor_did,
            processor_name=request.processor_name,
            license_number=request.license_number,
            supported_networks=request.supported_networks,
            compliance_certifications=request.compliance_certifications,
            jurisdiction=request.jurisdiction
        )
        
        # Store in database
        session = get_db_session()
        try:
            EntityVCService.store_entity_credential(credential, session)
        finally:
            session.close()
        
        return {
            "success": True,
            "credential": credential,
            "issuer": authority["info"]["name"]
        }
        
    except Exception as e:
        logger.error(f"[EntityVC] Failed to issue processor VC: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/v1/entity-vc/{entity_did}")
def get_entity_credentials(entity_did: str):
    """Get all credentials for an entity"""
    session = get_db_session()
    try:
        credentials = session.query(VerifiableCredential).filter_by(
            subject_did=entity_did
        ).all()
        
        return {
            "entity_did": entity_did,
            "credentials": [
                {
                    "credential_id": vc.credential_id,
                    "type": vc.credential_type,
                    "issuer": vc.issuer_did,
                    "issued_at": vc.issued_at.isoformat(),
                    "expires_at": vc.expires_at.isoformat() if vc.expires_at else None,
                    "revoked": vc.revoked,
                    "credential": vc.credential_data
                }
                for vc in credentials
            ]
        }
    finally:
        session.close()

@router.get("/api/v1/trust-registry/issuers/{credential_type}")
def get_trusted_issuers(credential_type: str):
    """Get list of trusted issuers for a credential type"""
    issuers = TrustRegistry.get_trusted_issuers(credential_type)
    return {
        "credential_type": credential_type,
        "trusted_issuers": issuers
    }

@router.get("/api/v1/trust-registry/verify")
def verify_issuer_trust(credential_type: str, issuer_did: str):
    """Verify if an issuer is trusted for a credential type"""
    is_trusted = TrustRegistry.is_trusted_issuer(credential_type, issuer_did)
    return {
        "credential_type": credential_type,
        "issuer_did": issuer_did,
        "is_trusted": is_trusted
    }
