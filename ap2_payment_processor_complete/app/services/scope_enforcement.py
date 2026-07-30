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
            # Check VC expiration date first
            vc_expiration = vc.get("expirationDate")
            if vc_expiration:
                expiry = datetime.fromisoformat(vc_expiration.replace("Z", ""))
                if datetime.utcnow() > expiry:
                    logger.warning(f"[Scope] VC expired: {vc_expiration}")
                    return False, f"Credential expired on {vc_expiration}"
            
            credential_subject = vc.get("credentialSubject", {})
            payment_scope = credential_subject.get("paymentScope")

            # AP2 IntentMandate delegation: derive the enforceable scope from the
            # standard mandate fields (max_amount cap, intent_expiry, merchants).
            if payment_scope is None and "natural_language_description" in credential_subject:
                payment_scope = {
                    "maxAmount": credential_subject.get("max_amount"),
                    "validUntil": credential_subject.get("intent_expiry"),
                    "allowedMerchants": credential_subject.get("merchants"),
                }

            if not payment_scope:
                return False, "No paymentScope or IntentMandate scope in credential"
            
            # Check maxAmount
            max_amount = payment_scope.get("maxAmount")
            if max_amount and amount > max_amount:
                logger.warning(f"[Scope] Amount ${amount} exceeds max ${max_amount}")
                return False, f"Amount ${amount} exceeds authorized limit ${max_amount}"
            
            # Check validUntil (payment scope expiry)
            valid_until = payment_scope.get("validUntil")
            if valid_until:
                expiry = datetime.fromisoformat(valid_until.replace("Z", ""))
                if datetime.utcnow() > expiry:
                    logger.warning(f"[Scope] Payment scope expired: {valid_until}")
                    return False, f"Payment authorization expired on {valid_until}"
            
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
