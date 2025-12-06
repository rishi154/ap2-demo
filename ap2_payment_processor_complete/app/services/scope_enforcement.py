"""Scope Enforcement for VC-based Authorization"""
from datetime import datetime
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

class ScopeEnforcement:
    """Enforce payment scopes from Verifiable Credentials"""
    
    @staticmethod
    def verify_payment_scope(vc: Dict, amount: float, merchant_id: str = None) -> tuple[bool, Optional[str]]:
        """
        Verify payment is within VC scope
        
        Returns:
            (is_valid, error_message)
        """
        try:
            credential_subject = vc.get("credentialSubject", {})
            payment_scope = credential_subject.get("paymentScope")
            
            if not payment_scope:
                return False, "No paymentScope in credential"
            
            # Check maxAmount
            max_amount = payment_scope.get("maxAmount")
            if max_amount and amount > max_amount:
                logger.warning(f"[Scope] Amount ${amount} exceeds max ${max_amount}")
                return False, f"Amount ${amount} exceeds authorized limit ${max_amount}"
            
            # Check validUntil
            valid_until = payment_scope.get("validUntil")
            if valid_until:
                expiry = datetime.fromisoformat(valid_until.replace("Z", ""))
                if datetime.utcnow() > expiry:
                    logger.warning(f"[Scope] Authorization expired: {valid_until}")
                    return False, f"Authorization expired on {valid_until}"
            
            # Check allowedMerchants
            allowed_merchants = payment_scope.get("allowedMerchants")
            if allowed_merchants and merchant_id:
                if merchant_id not in allowed_merchants:
                    logger.warning(f"[Scope] Merchant {merchant_id} not in allowed list")
                    return False, f"Merchant {merchant_id} not authorized"
            
            # Check maxTransactions (requires tracking)
            max_transactions = payment_scope.get("maxTransactions")
            if max_transactions:
                # This would require transaction counting - simplified for now
                logger.info(f"[Scope] maxTransactions limit: {max_transactions}")
            
            logger.info(f"[Scope] ✓ Payment within scope: ${amount}")
            return True, None
            
        except Exception as e:
            logger.error(f"[Scope] Verification failed: {e}")
            return False, f"Scope verification error: {str(e)}"
    
    @staticmethod
    def extract_user_did(vc: Dict) -> Optional[str]:
        """Extract user DID from VC issuer"""
        return vc.get("issuer")
    
    @staticmethod
    def extract_agent_did(vc: Dict) -> Optional[str]:
        """Extract agent DID from VC subject"""
        credential_subject = vc.get("credentialSubject", {})
        return credential_subject.get("id")
