"""Trust Registry Service - Validates VC issuers against trusted authorities"""
import logging
from typing import List, Dict, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class TrustRegistry:
    """
    Trust Registry for validating Verifiable Credential issuers.
    In production, this would query a distributed trust network.
    For demo, we maintain a local registry of trusted authorities.
    """
    
    # Dynamic trust registry - authorities register themselves
    # In production, this would be a distributed ledger or database
    TRUSTED_AUTHORITIES = {
        # AP2 IntentMandate — the standard user->agent delegation (self-sovereign).
        "IntentMandate": {
            "self-issued": True
        },
        # Legacy bespoke delegation credential (kept for backward compatibility).
        "AgentAuthorizationCredential": {
            # User-issued credentials (self-sovereign)
            # Any user DID can issue these to their agents
            "self-issued": True
        }
    }
    
    # Cache for authority keys (simulates persistent storage)
    _authority_cache = {}
    
    @classmethod
    def is_trusted_issuer(cls, credential_type: str, issuer_did: str) -> bool:
        """Check if issuer is trusted for given credential type"""
        
        # Get trusted issuers for this credential type
        trusted = cls.TRUSTED_AUTHORITIES.get(credential_type)
        
        if not trusted:
            logger.warning(f"[TrustRegistry] Unknown credential type: {credential_type}")
            return False
        
        # Check if self-issued is allowed
        if trusted.get("self-issued"):
            logger.info(f"[TrustRegistry] ✓ Self-issued {credential_type} allowed")
            return True
        
        # Check if issuer is in trusted list
        if issuer_did in trusted:
            authority = trusted[issuer_did]
            logger.info(f"[TrustRegistry] ✓ Trusted issuer: {authority['name']}")
            return True
        
        logger.warning(f"[TrustRegistry] ✗ Untrusted issuer for {credential_type}: {issuer_did[:40]}...")
        return False
    
    @classmethod
    def get_trusted_issuers(cls, credential_type: str) -> List[Dict]:
        """Get list of trusted issuers for credential type"""
        trusted = cls.TRUSTED_AUTHORITIES.get(credential_type, {})
        
        if trusted.get("self-issued"):
            return [{"type": "self-issued", "description": "User-issued credentials accepted"}]
        
        return [
            {"did": did, **info}
            for did, info in trusted.items()
        ]
    
    @classmethod
    def register_authority(cls, credential_type: str, authority_name: str, authority_type: str = "industry") -> Dict:
        """Register a new authority with dynamically generated DID (realistic approach)"""
        from app.crypto_utils import KeyManager
        from app.did_utils import DIDManager
        
        # Generate real keys for this authority
        private_key, public_key = KeyManager.generate_key_pair()
        issuer_did = DIDManager.generate_did_from_public_key(public_key)
        
        # Register in trust registry
        if credential_type not in cls.TRUSTED_AUTHORITIES:
            cls.TRUSTED_AUTHORITIES[credential_type] = {}
        
        cls.TRUSTED_AUTHORITIES[credential_type][issuer_did] = {
            "name": authority_name,
            "type": authority_type,
            "jurisdiction": "global"
        }
        
        # Cache keys for later use
        cls._authority_cache[issuer_did] = {
            "private_key": private_key,
            "public_key": public_key,
            "name": authority_name
        }
        
        logger.info(f"[TrustRegistry] ✓ Registered authority: {authority_name} ({issuer_did[:40]}...)")
        
        return {
            "issuer_did": issuer_did,
            "private_key": private_key,
            "public_key": public_key,
            "name": authority_name
        }
    
    @classmethod
    def get_authority_keys(cls, issuer_did: str) -> Optional[Dict]:
        """Get cached authority keys"""
        return cls._authority_cache.get(issuer_did)
    
    @classmethod
    def add_trusted_issuer(cls, credential_type: str, issuer_did: str, info: Dict):
        """Add a new trusted issuer (for dynamic trust management)"""
        if credential_type not in cls.TRUSTED_AUTHORITIES:
            cls.TRUSTED_AUTHORITIES[credential_type] = {}
        
        cls.TRUSTED_AUTHORITIES[credential_type][issuer_did] = info
        logger.info(f"[TrustRegistry] Added trusted issuer: {info.get('name', issuer_did)}")
    
    @classmethod
    def revoke_trusted_issuer(cls, credential_type: str, issuer_did: str):
        """Revoke trust from an issuer"""
        if credential_type in cls.TRUSTED_AUTHORITIES:
            if issuer_did in cls.TRUSTED_AUTHORITIES[credential_type]:
                del cls.TRUSTED_AUTHORITIES[credential_type][issuer_did]
                logger.info(f"[TrustRegistry] Revoked trust: {issuer_did[:40]}...")
    
    @classmethod
    def initialize_authorities(cls):
        """Initialize default authorities on startup"""
        # Use fixed DIDs for authorities (don't regenerate on each startup)
        
        # Fixed Business Registry Authority
        if "MerchantCredential" not in cls.TRUSTED_AUTHORITIES:
            cls.TRUSTED_AUTHORITIES["MerchantCredential"] = {}
        
        business_registry_did = "did:key:z6MkBusinessRegistryAuthority123456789"
        if business_registry_did not in cls.TRUSTED_AUTHORITIES["MerchantCredential"]:
            cls.TRUSTED_AUTHORITIES["MerchantCredential"][business_registry_did] = {
                "name": "Global Business Registry Authority",
                "type": "government",
                "jurisdiction": "global"
            }
            logger.info(f"[TrustRegistry] ✓ Registered authority: Global Business Registry Authority ({business_registry_did[:50]}...)")
        
        # Fixed Agent Certification Authority
        if "AgentCapabilityCredential" not in cls.TRUSTED_AUTHORITIES:
            cls.TRUSTED_AUTHORITIES["AgentCapabilityCredential"] = {}
        
        agent_cert_did = "did:key:z6MkAgentCertificationAuthority123456789"
        if agent_cert_did not in cls.TRUSTED_AUTHORITIES["AgentCapabilityCredential"]:
            cls.TRUSTED_AUTHORITIES["AgentCapabilityCredential"][agent_cert_did] = {
                "name": "AI Agent Certification Authority",
                "type": "industry",
                "jurisdiction": "global"
            }
            logger.info(f"[TrustRegistry] ✓ Registered authority: AI Agent Certification Authority ({agent_cert_did[:50]}...)")
        
        # Fixed Financial Regulator
        if "PaymentProcessorCredential" not in cls.TRUSTED_AUTHORITIES:
            cls.TRUSTED_AUTHORITIES["PaymentProcessorCredential"] = {}
        
        financial_did = "did:key:z6MkFinancialRegulatoryAuthority123456789"
        if financial_did not in cls.TRUSTED_AUTHORITIES["PaymentProcessorCredential"]:
            cls.TRUSTED_AUTHORITIES["PaymentProcessorCredential"][financial_did] = {
                "name": "Financial Services Regulatory Authority",
                "type": "government",
                "jurisdiction": "global"
            }
            logger.info(f"[TrustRegistry] ✓ Registered authority: Financial Services Regulatory Authority ({financial_did[:50]}...)")
        
        logger.info(f"[TrustRegistry] ✓ Initialized 3 authorities")
    
    @classmethod
    def get_authority_for_credential_type(cls, credential_type: str) -> Optional[Dict]:
        """Get the first registered authority for a credential type"""
        authorities = cls.TRUSTED_AUTHORITIES.get(credential_type, {})
        
        if authorities.get("self-issued"):
            return None  # Self-issued, no authority needed
        
        # Get first authority DID
        for issuer_did in authorities.keys():
            cached = cls._authority_cache.get(issuer_did)
            if cached:
                return {
                    "issuer_did": issuer_did,
                    **cached
                }
        
        return None
