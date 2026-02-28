"""Trust Registry - Trusted Issuer Verification"""
from typing import Dict, Set, Optional


class TrustRegistry:
    """Manages trusted credential issuers"""
    
    # Default trusted authorities (can be overridden)
    TRUSTED_AUTHORITIES: Dict[str, Set[str]] = {
        "PaymentAuthorization": {
            "did:key:user",  # Users can issue to their own agents
        },
        "MerchantCredential": {
            "did:key:business_registry",
        },
        "AgentCapabilityCredential": {
            "did:key:agent_certification_authority",
        },
        "SupplierCredential": {
            "did:key:business_registry",
        },
    }
    
    @classmethod
    def is_trusted_issuer(cls, credential_type: str, issuer_did: str) -> bool:
        """
        Check if issuer is trusted for credential type
        
        Args:
            credential_type: Type of credential
            issuer_did: DID of issuer
            
        Returns:
            True if trusted, False otherwise
        """
        trusted_issuers = cls.TRUSTED_AUTHORITIES.get(credential_type, set())
        
        # Check exact match
        if issuer_did in trusted_issuers:
            return True
        
        # Check prefix match (for user-issued credentials)
        for trusted in trusted_issuers:
            if trusted.endswith(":user") and issuer_did.startswith("did:key:"):
                return True
        
        return False
    
    @classmethod
    def add_trusted_issuer(cls, credential_type: str, issuer_did: str):
        """Add a trusted issuer for a credential type"""
        if credential_type not in cls.TRUSTED_AUTHORITIES:
            cls.TRUSTED_AUTHORITIES[credential_type] = set()
        cls.TRUSTED_AUTHORITIES[credential_type].add(issuer_did)
    
    @classmethod
    def remove_trusted_issuer(cls, credential_type: str, issuer_did: str):
        """Remove a trusted issuer"""
        if credential_type in cls.TRUSTED_AUTHORITIES:
            cls.TRUSTED_AUTHORITIES[credential_type].discard(issuer_did)
    
    @classmethod
    def get_trusted_issuers(cls, credential_type: str) -> Set[str]:
        """Get all trusted issuers for a credential type"""
        return cls.TRUSTED_AUTHORITIES.get(credential_type, set())
