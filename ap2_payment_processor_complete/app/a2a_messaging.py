"""A2A (Agent-to-Agent) Messaging Service - DIDComm Compatible"""
import json
import logging
from typing import Dict, Any
from app.didcomm_messaging import DIDCommMessaging, MessageTypes

logger = logging.getLogger(__name__)

class A2AMessaging:
    """DIDComm-based A2A messaging"""
    
    @staticmethod
    def create_message(from_did: str, to_did: str, message_type: str, body: dict, private_key) -> Dict:
        """Create signed DIDComm message"""
        # Map legacy message types to DIDComm URIs
        type_mapping = {
            "create_cart": MessageTypes.CART_CREATE,
            "check_fraud": MessageTypes.FRAUD_CHECK,
            "authorize_payment": MessageTypes.PAYMENT_AUTHORIZE,
            "payment_request": MessageTypes.PAYMENT_REQUEST
        }
        
        type_uri = type_mapping.get(message_type, f"https://didcomm.org/ap2/1.0/{message_type}")
        
        # Create DIDComm signed message
        didcomm_message = DIDCommMessaging.create_signed_message(
            type_uri=type_uri,
            from_did=from_did,
            to=[to_did],
            body=body,
            private_key=private_key
        )
        
        logger.info(f"[A2A] Created DIDComm message: {from_did[:20]}... → {to_did[:20]}... ({type_uri})")
        return didcomm_message
    
    @staticmethod
    def verify_message(message: Dict, from_public_key) -> bool:
        """Verify DIDComm message signature"""
        is_valid = DIDCommMessaging.verify_signed_message(message, from_public_key)
        logger.info(f"[A2A] Message verification: {'✓ Valid' if is_valid else '✗ Invalid'}")
        return is_valid

class AgentRegistry:
    """Registry of agent endpoints"""
    
    AGENTS = {
        "system_shopping_agent": {
            "type": "shopping",
            "endpoint": "/api/v1/agents/shopping/receive"
        },
        "system_merchant_agent": {
            "type": "merchant",
            "endpoint": "/api/v1/agents/merchant/receive"
        },
        "system_fraud_agent": {
            "type": "fraud",
            "endpoint": "/api/v1/agents/fraud/receive"
        },
        "system_payment_network_agent": {
            "type": "payment_network",
            "endpoint": "/api/v1/agents/payment/receive"
        }
    }
    
    @classmethod
    def get_agent_by_type(cls, agent_type: str) -> str:
        """Get agent_id by type"""
        for agent_id, info in cls.AGENTS.items():
            if info["type"] == agent_type:
                return agent_id
        return None
    
    @classmethod
    def get_endpoint(cls, agent_id: str) -> str:
        """Get agent endpoint"""
        return cls.AGENTS.get(agent_id, {}).get("endpoint")
