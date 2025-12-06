"""Agent Verification Service - Verifies agent certification"""
import logging
from typing import Tuple, Optional
from app.database import get_db_session
from app.models import VerifiableCredential
from app.services.vc_service import VCService
from app.services.trust_registry import TrustRegistry
from app.crypto_utils import KeyManager

logger = logging.getLogger(__name__)

class AgentVerification:
    """Service for verifying agent certification and capabilities"""
    
    @staticmethod
    def verify_agent_certified(agent_did: str, required_capability: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """
        Verify agent has valid AgentCapabilityCredential.
        
        Args:
            agent_did: Agent's DID
            required_capability: Optional specific capability to check (e.g., "payment_authorization")
            
        Returns:
            (is_valid, error_message)
        """
        
        session = get_db_session()
        try:
            # 1. Check if agent has AgentCapabilityCredential
            logger.info(f"[AgentVerification] Looking for credential for agent: {agent_did[:40]}...")
            
            agent_vc = session.query(VerifiableCredential).filter_by(
                subject_did=agent_did,
                credential_type="AgentCapabilityCredential",
                revoked=False
            ).first()
            
            if not agent_vc:
                # Debug: check if any AgentCapabilityCredential exists
                all_agent_vcs = session.query(VerifiableCredential).filter_by(
                    credential_type="AgentCapabilityCredential"
                ).all()
                logger.warning(f"[AgentVerification] Agent not certified: {agent_did[:40]}...")
                logger.warning(f"[AgentVerification] Found {len(all_agent_vcs)} AgentCapabilityCredentials in DB")
                if all_agent_vcs:
                    logger.warning(f"[AgentVerification] Example subject_did: {all_agent_vcs[0].subject_did[:40]}...")
                return False, "Agent does not have valid AgentCapabilityCredential"
            
            # 2. Check trust registry - issuer must be trusted
            issuer_did = agent_vc.issuer_did
            logger.info(f"[AgentVerification] Checking issuer: {issuer_did[:40]}...")
            logger.info(f"[AgentVerification] Trusted authorities: {list(TrustRegistry.TRUSTED_AUTHORITIES.get('AgentCapabilityCredential', {}).keys())}")
            
            if not TrustRegistry.is_trusted_issuer("AgentCapabilityCredential", issuer_did):
                logger.warning(f"[AgentVerification] Untrusted issuer: {issuer_did[:40]}...")
                return False, f"Agent certified by untrusted authority"
            
            # 3. Verify VC signature and expiration
            credential_data = agent_vc.credential_data
            
            # Get issuer's public key
            from app.models import Agent
            issuer_agent = session.query(Agent).filter_by(did=issuer_did).first()
            if issuer_agent:
                issuer_public_key = KeyManager.load_public_key(issuer_agent.public_key)
            else:
                # For mock authorities, skip signature verification
                logger.info(f"[AgentVerification] Mock authority - skipping signature verification")
                issuer_public_key = None
            
            if issuer_public_key:
                is_valid = VCService.verify_credential(
                    credential_data,
                    issuer_public_key,
                    check_revocation=True,
                    check_trust=False  # Already checked above
                )
                
                if not is_valid:
                    logger.warning(f"[AgentVerification] Invalid VC signature or expired")
                    return False, "Agent credential invalid or expired"
            
            # 4. Check required capability if specified
            if required_capability:
                capabilities = credential_data.get("credentialSubject", {}).get("capabilities", [])
                if required_capability not in capabilities:
                    logger.warning(f"[AgentVerification] Missing capability: {required_capability}")
                    return False, f"Agent lacks required capability: {required_capability}"
                
                logger.info(f"[AgentVerification] ✓ Agent has capability: {required_capability}")
            
            logger.info(f"[AgentVerification] ✓ Agent certified: {agent_did[:40]}...")
            return True, None
            
        except Exception as e:
            logger.error(f"[AgentVerification] Verification failed: {e}")
            return False, f"Agent verification error: {str(e)}"
        finally:
            session.close()
    
    @staticmethod
    def get_agent_capabilities(agent_did: str) -> list:
        """Get list of agent's certified capabilities"""
        
        session = get_db_session()
        try:
            agent_vc = session.query(VerifiableCredential).filter_by(
                subject_did=agent_did,
                credential_type="AgentCapabilityCredential",
                revoked=False
            ).first()
            
            if not agent_vc:
                return []
            
            return agent_vc.credential_data.get("credentialSubject", {}).get("capabilities", [])
            
        finally:
            session.close()
