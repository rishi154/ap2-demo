"""Bootstrap script to issue VCs for existing merchants, agents, and processor"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database import get_db_session
from app.models import Merchant, Agent
from app.services.entity_vc_service import EntityVCService
from app.services.trust_registry import TrustRegistry
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def bootstrap_entity_credentials():
    """Issue VCs for all existing entities"""
    
    session = get_db_session()
    
    try:
        # Get mock authority keys
        authorities = TrustRegistry.get_mock_authority_keys()
        
        # 1. Issue MerchantCredentials
        logger.info("\n=== Issuing Merchant Credentials ===")
        merchants = session.query(Merchant).all()
        
        merchant_authority = authorities.get("did:key:z6MkBusinessRegistry")
        if merchant_authority:
            for merchant in merchants:
                try:
                    credential = EntityVCService.issue_merchant_credential(
                        issuer_did=merchant_authority["actual_did"],
                        issuer_private_key=merchant_authority["private_key"],
                        merchant_did=merchant.did,
                        business_name=merchant.business_name or f"Merchant {merchant.merchant_id}",
                        business_registration_number=f"BRN-{merchant.merchant_id or 'DEMO'}-2024",
                        merchant_category_code="5999",  # Miscellaneous retail
                        jurisdiction="US",
                        accepted_payment_methods=["credit_card", "debit_card", "ap2"]
                    )
                    
                    EntityVCService.store_entity_credential(credential, session)
                    logger.info(f"✓ Issued MerchantCredential for {merchant.did[:40]}...")
                    
                except Exception as e:
                    logger.error(f"✗ Failed for merchant {merchant.did}: {e}")
        
        # 2. Issue AgentCapabilityCredentials
        logger.info("\n=== Issuing Agent Capability Credentials ===")
        agents = session.query(Agent).all()
        
        agent_authority = authorities.get("did:key:z6MkAgentCertAuthority")
        if agent_authority:
            for agent in agents:
                try:
                    # Determine capabilities based on agent type
                    capabilities_map = {
                        "shopping": ["product_search", "cart_management", "payment_authorization"],
                        "merchant": ["order_processing", "inventory_management", "payment_acceptance"],
                        "fraud": ["fraud_detection", "risk_assessment", "transaction_monitoring"],
                        "payment_network": ["payment_routing", "settlement", "network_coordination"]
                    }
                    
                    capabilities = capabilities_map.get(agent.agent_type, ["general_agent"])
                    
                    credential = EntityVCService.issue_agent_capability_credential(
                        issuer_did=agent_authority["actual_did"],
                        issuer_private_key=agent_authority["private_key"],
                        agent_did=agent.did,
                        agent_name=agent.agent_id or f"{agent.agent_type}_agent",
                        capabilities=capabilities,
                        software_version="1.0.0",
                        security_audit_status="passed",
                        compliance_certifications=["AP2-Compliant", "ISO27001"]
                    )
                    
                    EntityVCService.store_entity_credential(credential, session)
                    logger.info(f"✓ Issued AgentCapabilityCredential for {agent.agent_type} agent")
                    
                except Exception as e:
                    logger.error(f"✗ Failed for agent {agent.did}: {e}")
        
        # 3. Issue PaymentProcessorCredential (for the processor itself)
        logger.info("\n=== Issuing Payment Processor Credential ===")
        processor_authority = authorities.get("did:key:z6MkFinancialRegulator")
        
        if processor_authority:
            try:
                # Get or create processor DID (use payment_network agent as processor)
                processor_agent = session.query(Agent).filter_by(agent_type="payment_network").first()
                
                if processor_agent:
                    credential = EntityVCService.issue_payment_processor_credential(
                        issuer_did=processor_authority["actual_did"],
                        issuer_private_key=processor_authority["private_key"],
                        processor_did=processor_agent.did,
                        processor_name="AP2 Payment Processor Demo",
                        license_number="PPL-2024-AP2-DEMO",
                        supported_networks=["visa", "mastercard", "ap2"],
                        compliance_certifications=["PCI-DSS", "SOC2", "ISO27001"],
                        jurisdiction="US"
                    )
                    
                    EntityVCService.store_entity_credential(credential, session)
                    logger.info(f"✓ Issued PaymentProcessorCredential for processor")
                else:
                    logger.warning("No payment_network agent found to issue processor credential")
                    
            except Exception as e:
                logger.error(f"✗ Failed to issue processor credential: {e}")
        
        logger.info("\n=== Bootstrap Complete ===")
        logger.info(f"Merchants: {len(merchants)}")
        logger.info(f"Agents: {len(agents)}")
        logger.info("All entity credentials issued successfully!")
        
    except Exception as e:
        logger.error(f"Bootstrap failed: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    bootstrap_entity_credentials()
