"""Scope Enforcement - Payment Authorization Validation"""
from datetime import datetime
from typing import Tuple, Optional, Dict, Any


class ScopeEnforcement:
    """Enforces payment scope restrictions from Verifiable Credentials"""
    
    @staticmethod
    def verify_payment_scope(
        credential: Dict[str, Any],
        amount: float,
        merchant_id: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Verify payment is within authorized scope
        
        Args:
            credential: Verifiable Credential with paymentScope
            amount: Payment amount to verify
            merchant_id: Merchant DID (optional)
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            # Extract payment scope
            cred_subject = credential.get("credentialSubject", {})
            payment_scope = cred_subject.get("paymentScope", {})
            
            if not payment_scope:
                return False, "No paymentScope found in credential"
            
            # Check expiration
            valid_until = payment_scope.get("validUntil")
            if valid_until:
                expiry = datetime.fromisoformat(valid_until.replace("Z", ""))
                if datetime.utcnow() > expiry:
                    return False, "Payment authorization expired"
            
            # Check max amount
            max_amount = payment_scope.get("maxAmount")
            if max_amount and amount > max_amount:
                return False, f"Amount ${amount} exceeds max ${max_amount}"
            
            # Check allowed merchants
            if merchant_id:
                allowed_merchants = payment_scope.get("allowedMerchants", [])
                if allowed_merchants and merchant_id not in allowed_merchants:
                    # Check if "any" or wildcard
                    if "any" not in allowed_merchants and "*" not in allowed_merchants:
                        return False, f"Merchant {merchant_id} not authorized"
            
            # Check allowed categories
            allowed_categories = payment_scope.get("allowedCategories", [])
            # Note: Category checking requires merchant metadata
            # This is a placeholder for application-level validation
            
            # Check requires approval
            requires_approval = payment_scope.get("requiresApproval", False)
            approval_threshold = payment_scope.get("approvalThreshold", 0)
            
            if requires_approval and amount > approval_threshold:
                return False, f"Amount ${amount} requires manual approval (threshold: ${approval_threshold})"
            
            return True, None
            
        except Exception as e:
            return False, f"Scope verification error: {str(e)}"
    
    @staticmethod
    def extract_payment_scope(credential: Dict[str, Any]) -> Dict[str, Any]:
        """Extract paymentScope from credential"""
        cred_subject = credential.get("credentialSubject", {})
        return cred_subject.get("paymentScope", {})
    
    @staticmethod
    def check_transaction_limit(
        credential: Dict[str, Any],
        current_count: int
    ) -> Tuple[bool, Optional[str]]:
        """Check if transaction count is within limits"""
        payment_scope = ScopeEnforcement.extract_payment_scope(credential)
        max_transactions = payment_scope.get("maxTransactions")
        
        if max_transactions and current_count >= max_transactions:
            return False, f"Transaction limit reached ({max_transactions})"
        
        return True, None
