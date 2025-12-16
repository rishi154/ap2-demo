"""Agent and merchant initialization"""
import logging
from app.database import get_db_session
from app.models import Agent, Merchant, VerifiableCredential
from app.crypto_utils import KeyManager
from app.did_utils import DIDManager
from app.key_manager import encrypt_private_key
from app.services.entity_vc_service import EntityVCService

logger = logging.getLogger(__name__)

SYSTEM_AGENTS = [
    ("system_shopping_agent", "shopping"),
    ("system_merchant_agent", "merchant"),
    ("system_fraud_agent", "fraud"),
    ("system_payment_network_agent", "payment_network")
]

def initialize_agents():
    """Create system agents and merchant if they don't exist"""
    session = get_db_session()
    try:
        # Create agents
        for agent_id, agent_type in SYSTEM_AGENTS:
            try:
                existing = session.query(Agent).filter_by(agent_id=agent_id).first()
                if existing:
                    logger.info(f"✓ Agent {agent_id} already exists, skipping")
                    continue
                
                private_key, public_key = KeyManager.generate_key_pair()
                private_key_pem = KeyManager.serialize_private_key(private_key)
                public_key_pem = KeyManager.serialize_public_key(public_key)
                did = DIDManager.generate_did_from_public_key(public_key)
                did_document = DIDManager.did_to_did_document(did, public_key_pem)
                
                agent = Agent(
                    did=did,
                    agent_id=agent_id,
                    agent_type=agent_type,
                    public_key=public_key_pem,
                    private_key_encrypted=encrypt_private_key(private_key_pem),
                    did_document=did_document
                )
                session.add(agent)
                session.flush()  # Get agent DID
                
                # Issue AgentCapabilityCredential
                try:
                    vc = EntityVCService.issue_agent_capability_credential(
                        agent_did=did,
                        agent_type=agent_type
                    )
                    
                    from datetime import datetime as dt
                    issued_at = dt.fromisoformat(vc['issuanceDate'].replace('Z', '+00:00'))
                    expires_at = dt.fromisoformat(vc['expirationDate'].replace('Z', '+00:00'))
                    
                    vc_record = VerifiableCredential(
                        credential_id=vc['id'],
                        issuer_did=vc['issuer'],
                        subject_did=vc['credentialSubject']['id'],
                        credential_type='AgentCapabilityCredential',
                        credential_data=vc,
                        issued_at=issued_at,
                        expires_at=expires_at
                    )
                    session.add(vc_record)
                    session.flush()
                    logger.info(f"✓ Issued AgentCapabilityCredential for {agent_id}")
                except Exception as e:
                    logger.error(f"Failed to issue AgentCapabilityCredential for {agent_id}: {e}")
                    import traceback
                    logger.error(traceback.format_exc())
            except Exception as e:
                logger.error(f"Failed to create agent {agent_id}: {e}")
                session.rollback()
                continue
        
        # Create merchants
        merchants_to_create = [
            ("system_merchant", "System Merchant", "SYS-MERCH-001"),
            ("merchant_demo_001", "Demo Merchant", "DEMO-MERCH-001")
        ]
        
        for merchant_id, business_name, reg_number in merchants_to_create:
            try:
                existing = session.query(Merchant).filter_by(merchant_id=merchant_id).first()
                if existing:
                    logger.info(f"✓ Merchant {merchant_id} already exists, skipping")
                    continue
                
                private_key, public_key = KeyManager.generate_key_pair()
                private_key_pem = KeyManager.serialize_private_key(private_key)
                public_key_pem = KeyManager.serialize_public_key(public_key)
                did = DIDManager.generate_did_from_public_key(public_key)
                did_document = DIDManager.did_to_did_document(did, public_key_pem)
                
                merchant = Merchant(
                    did=did,
                    merchant_id=merchant_id,
                    business_name=business_name,
                    public_key=public_key_pem,
                    did_document=did_document
                )
                session.add(merchant)
                session.flush()
                
                # Issue MerchantCredential
                try:
                    vc = EntityVCService.issue_merchant_credential(
                        merchant_did=did,
                        business_name=business_name,
                        registration_number=reg_number
                    )
                    
                    from datetime import datetime as dt
                    issued_at = dt.fromisoformat(vc['issuanceDate'].replace('Z', '+00:00'))
                    expires_at = dt.fromisoformat(vc['expirationDate'].replace('Z', '+00:00'))
                    
                    vc_record = VerifiableCredential(
                        credential_id=vc['id'],
                        issuer_did=vc['issuer'],
                        subject_did=vc['credentialSubject']['id'],
                        credential_type='MerchantCredential',
                        credential_data=vc,
                        issued_at=issued_at,
                        expires_at=expires_at
                    )
                    session.add(vc_record)
                    session.flush()
                    logger.info(f"✓ Issued MerchantCredential for {merchant_id}")
                except Exception as e:
                    logger.error(f"Failed to issue MerchantCredential for {merchant_id}: {e}")
                    import traceback
                    logger.error(traceback.format_exc())
            except Exception as e:
                logger.error(f"Failed to create merchant {merchant_id}: {e}")
                session.rollback()
                continue
        
        session.commit()
        logger.info("✓ System agents and merchant initialized")
    except Exception as e:
        session.rollback()
        logger.error(f"Agent initialization failed: {e}")
        raise
    finally:
        session.close()
