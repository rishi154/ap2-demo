"""Entity VC Service - Issue VCs for merchants, agents, and processors"""
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional
from app.services.vc_service import VCService
from app.services.trust_registry import TrustRegistry

logger = logging.getLogger(__name__)

class EntityVCService:
    """Service for issuing entity-specific Verifiable Credentials"""
    
    @staticmethod
    def issue_merchant_credential(
        merchant_did: str,
        business_name: str,
        registration_number: str,
        merchant_category_code: str = "5999",
        jurisdiction: str = "US",
        accepted_payment_methods: list = None,
        expiration_days: int = 730  # 2 years
    ) -> Dict:
        """
        Issue a MerchantCredential proving business legitimacy.
        Uses dynamically registered Business Registry Authority.
        """
        
        # Get registered authority for MerchantCredential
        authority = TrustRegistry.get_authority_for_credential_type("MerchantCredential")
        if not authority:
            raise Exception("No trusted authority registered for MerchantCredential")
        
        issuer_did = authority["issuer_did"]
        issuer_private_key = authority["private_key"]
        
        if accepted_payment_methods is None:
            accepted_payment_methods = ["card", "bank_transfer"]
        
        claims = {
            "businessName": business_name,
            "businessRegistrationNumber": registration_number,
            "merchantCategoryCode": merchant_category_code,
            "jurisdiction": jurisdiction,
            "acceptedPaymentMethods": accepted_payment_methods,
            "verificationStatus": "verified",
            "issuedBy": issuer_did
        }
        
        credential = VCService.issue_credential(
            issuer_did=issuer_did,
            issuer_private_key=issuer_private_key,
            subject_did=merchant_did,
            credential_type="MerchantCredential",
            claims=claims,
            expiration_days=expiration_days
        )
        
        logger.info(f"[EntityVC] Issued MerchantCredential for {business_name}")
        return credential
    
    @staticmethod
    def issue_agent_capability_credential(
        agent_did: str,
        agent_type: str,
        expiration_days: int = 365  # 1 year
    ) -> Dict:
        """
        Issue an AgentCapabilityCredential proving agent certification.
        Uses dynamically registered Agent Certification Authority.
        """
        
        # Get registered authority for AgentCapabilityCredential
        authority = TrustRegistry.get_authority_for_credential_type("AgentCapabilityCredential")
        if not authority:
            raise Exception("No trusted authority registered for AgentCapabilityCredential")
        
        issuer_did = authority["issuer_did"]
        issuer_private_key = authority["private_key"]
        
        # Map agent type to capabilities
        capability_map = {
            "shopping": ["product_search", "cart_management", "payment_authorization"],
            "merchant": ["order_processing", "inventory_management"],
            "fraud": ["fraud_detection", "risk_assessment"],
            "payment_network": ["payment_routing", "transaction_processing"]
        }
        
        capabilities = capability_map.get(agent_type, ["basic_operations"])
        
        claims = {
            "agentName": f"{agent_type.title()} Agent",
            "capabilities": capabilities,
            "softwareVersion": "1.0.0",
            "securityAuditStatus": "passed",
            "complianceCertifications": ["AP2-Compliant"],
            "certificationLevel": "standard",
            "issuedBy": issuer_did
        }
        
        credential = VCService.issue_credential(
            issuer_did=issuer_did,
            issuer_private_key=issuer_private_key,
            subject_did=agent_did,
            credential_type="AgentCapabilityCredential",
            claims=claims,
            expiration_days=expiration_days
        )
        
        logger.info(f"[EntityVC] Issued AgentCapabilityCredential for {agent_type} agent")
        return credential
    
    @staticmethod
    def issue_payment_processor_credential(
        issuer_did: str,
        issuer_private_key,
        processor_did: str,
        processor_name: str,
        license_number: str,
        supported_networks: list,
        compliance_certifications: list,
        jurisdiction: str,
        expiration_days: int = 1095  # 3 years
    ) -> Dict:
        """
        Issue a PaymentProcessorCredential proving authorization to process payments.
        In production, issued by financial regulatory authorities.
        """
        
        claims = {
            "processorName": processor_name,
            "licenseNumber": license_number,
            "supportedNetworks": supported_networks,
            "complianceCertifications": compliance_certifications,
            "jurisdiction": jurisdiction,
            "regulatoryStatus": "active",
            "issuedBy": issuer_did
        }
        
        credential = VCService.issue_credential(
            issuer_did=issuer_did,
            issuer_private_key=issuer_private_key,
            subject_did=processor_did,
            credential_type="PaymentProcessorCredential",
            claims=claims,
            expiration_days=expiration_days
        )
        
        logger.info(f"[EntityVC] Issued PaymentProcessorCredential for {processor_name}")
        return credential
    
    @staticmethod
    def verify_entity_credential(credential: Dict, issuer_public_key) -> tuple[bool, Optional[str]]:
        """
        Verify an entity credential including trust registry check.
        Returns (is_valid, error_message)
        """
        
        # Extract credential type
        cred_types = credential.get("type", [])
        credential_type = None
        for ct in cred_types:
            if ct != "VerifiableCredential":
                credential_type = ct
                break
        
        if not credential_type:
            return False, "Unknown credential type"
        
        # Check trust registry
        issuer_did = credential.get("issuer")
        if not TrustRegistry.is_trusted_issuer(credential_type, issuer_did):
            return False, f"Untrusted issuer for {credential_type}"
        
        # Verify cryptographic signature
        is_valid = VCService.verify_credential(credential, issuer_public_key)
        if not is_valid:
            return False, "Invalid signature or expired"
        
        return True, None
    
    @staticmethod
    def store_entity_credential(credential: Dict, db_session):
        """Store entity credential in database"""
        from app.models import VerifiableCredential
        
        credential_id = credential.get("id")
        issuer_did = credential.get("issuer")
        subject_did = credential.get("credentialSubject", {}).get("id")
        
        # Extract credential type
        cred_types = credential.get("type", [])
        credential_type = None
        for ct in cred_types:
            if ct != "VerifiableCredential":
                credential_type = ct
                break
        
        # Parse dates
        issued_at = datetime.fromisoformat(credential.get("issuanceDate").replace("Z", ""))
        expires_at = datetime.fromisoformat(credential.get("expirationDate").replace("Z", ""))
        
        # Check if already exists
        existing = db_session.query(VerifiableCredential).filter_by(
            credential_id=credential_id
        ).first()
        
        if existing:
            logger.info(f"[EntityVC] Credential already exists: {credential_id}")
            return existing
        
        # Create new record
        vc_record = VerifiableCredential(
            credential_id=credential_id,
            issuer_did=issuer_did,
            subject_did=subject_did,
            credential_type=credential_type,
            credential_data=credential,
            issued_at=issued_at,
            expires_at=expires_at,
            revoked=False
        )
        
        db_session.add(vc_record)
        db_session.commit()
        
        logger.info(f"[EntityVC] Stored {credential_type} in database")
        return vc_record
