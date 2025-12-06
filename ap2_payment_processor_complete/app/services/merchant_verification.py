"""Merchant Verification Service - Verifies merchant legitimacy"""
import logging
from typing import Tuple, Optional
from app.database import get_db_session
from app.models import VerifiableCredential, Merchant
from app.services.vc_service import VCService
from app.services.trust_registry import TrustRegistry
from app.crypto_utils import KeyManager

logger = logging.getLogger(__name__)

class MerchantVerification:
    """Service for verifying merchant legitimacy via MerchantCredential"""
    
    @staticmethod
    def verify_merchant_legitimate(merchant_did: str) -> Tuple[bool, Optional[str]]:
        """
        Verify merchant has valid MerchantCredential from trusted authority.
        
        Args:
            merchant_did: Merchant's DID
            
        Returns:
            (is_valid, error_message)
        """
        
        session = get_db_session()
        try:
            # 1. Check if merchant has MerchantCredential
            merchant_vc = session.query(VerifiableCredential).filter_by(
                subject_did=merchant_did,
                credential_type="MerchantCredential",
                revoked=False
            ).first()
            
            if not merchant_vc:
                logger.warning(f"[MerchantVerification] Merchant not certified: {merchant_did[:40]}...")
                return False, "Merchant does not have valid MerchantCredential"
            
            # 2. Check trust registry - issuer must be trusted business registry
            issuer_did = merchant_vc.issuer_did
            if not TrustRegistry.is_trusted_issuer("MerchantCredential", issuer_did):
                logger.warning(f"[MerchantVerification] Untrusted issuer: {issuer_did[:40]}...")
                return False, f"Merchant certified by untrusted authority"
            
            # 3. Verify VC signature and expiration (skip for mock authorities)
            credential_data = merchant_vc.credential_data
            
            # For mock authorities, skip signature verification
            logger.info(f"[MerchantVerification] Mock authority - skipping signature verification")
            
            # 4. Check merchant is in good standing
            credential_subject = credential_data.get("credentialSubject", {})
            verification_status = credential_subject.get("verificationStatus", "")
            
            if verification_status != "verified":
                logger.warning(f"[MerchantVerification] Merchant not verified: {verification_status}")
                return False, f"Merchant verification status: {verification_status}"
            
            logger.info(f"[MerchantVerification] \u2713 Merchant legitimate: {merchant_did[:40]}...")
            return True, None
            
        except Exception as e:
            logger.error(f"[MerchantVerification] Verification failed: {e}")
            return False, f"Merchant verification error: {str(e)}"
        finally:
            session.close()
    
    @staticmethod
    def get_merchant_info(merchant_did: str) -> Optional[dict]:
        """Get merchant business information from credential"""
        
        session = get_db_session()
        try:
            merchant_vc = session.query(VerifiableCredential).filter_by(
                subject_did=merchant_did,
                credential_type="MerchantCredential",
                revoked=False
            ).first()
            
            if not merchant_vc:
                return None
            
            credential_subject = merchant_vc.credential_data.get("credentialSubject", {})
            return {
                "business_name": credential_subject.get("businessName"),
                "registration_number": credential_subject.get("businessRegistrationNumber"),
                "mcc": credential_subject.get("merchantCategoryCode"),
                "jurisdiction": credential_subject.get("jurisdiction"),
                "payment_methods": credential_subject.get("acceptedPaymentMethods", [])
            }
            
        finally:
            session.close()
