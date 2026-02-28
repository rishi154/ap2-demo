"""Agent receive endpoints for A2A messages"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

class A2AMessageReceive(BaseModel):
    # DIDComm message format
    id: str = None
    type: str
    from_field: str = None
    to: str = None
    created_time: str = None
    body: Dict
    jws: str = None
    
    # Legacy fields for backward compatibility
    from_did: str = None
    to_did: str = None
    message_type: str = None
    signature: str = None
    
    class Config:
        fields = {'from_field': 'from'}
    
    def get_from_did(self) -> str:
        return self.from_field or self.from_did
    
    def get_to_did(self) -> str:
        return self.to or self.to_did
    
    def get_message_type(self) -> str:
        return self.type or self.message_type

@router.post("/agents/shopping/receive")
async def shopping_agent_receive(message: A2AMessageReceive):
    """Shopping agent receives A2A messages"""
    logger.info(f"[SHOPPING AGENT] Received A2A message: {message.message_type}")
    
    # Process based on message type
    if message.message_type == "user_request":
        return {
            "status": "processing",
            "agent": "shopping",
            "message": "Product search initiated"
        }
    
    return {"status": "received", "agent": "shopping"}

@router.post("/agents/merchant/receive")
async def merchant_agent_receive(message: A2AMessageReceive):
    """Merchant agent receives A2A messages"""
    msg_type = message.get_message_type()
    logger.info(f"[MERCHANT AGENT] Received A2A message: {msg_type}")
    
    # Verify message signature
    if message.jws or (hasattr(message, 'signature') and message.signature):
        from app.didcomm_messaging import DIDCommMessaging
        from app.crypto_utils import KeyManager
        from app.database import get_db_session
        from app.models import Agent
        
        session = get_db_session()
        try:
            # Get sender's public key
            sender_did = message.get_from_did()
            sender_agent = session.query(Agent).filter_by(did=sender_did).first()
            
            if not sender_agent:
                raise HTTPException(401, f"Unknown sender DID: {sender_did}")
            
            sender_public_key = KeyManager.load_public_key(sender_agent.public_key)
            
            # Verify signature
            if not DIDCommMessaging.verify_signed_message(message.dict(), sender_public_key):
                raise HTTPException(401, "Invalid message signature")
            
            logger.info(f"[MERCHANT AGENT] ✓ Signature verified from {sender_did[:30]}...")
        finally:
            session.close()
    
    if msg_type == "create_cart":
        from app.a2a_client import A2AClient
        from app.agent.agent_key_loader import load_agent_keys
        from app.didcomm_messaging import MessageTypes
        
        # Process cart creation
        body = message.body
        cart_data = {
            "cart_id": f"cart_{body.get('user_id', 'unknown')}",
            "items": body.get("product_ids", []),
            "total": body.get("product_price", 0)
        }
        
        # Forward to fraud agent via A2A
        fraud_result = {}
        try:
            from app.didcomm_messaging import DIDCommMessage
            
            merchant_keys = load_agent_keys("system_merchant_agent")
            fraud_agents = await A2AClient.discover_agents(agent_type="fraud")
            
            if fraud_agents:
                fraud_did = fraud_agents[0]["did"]
                
                # Sign message locally (private key never leaves this agent)
                didcomm_msg = DIDCommMessage.create(
                    from_did=merchant_keys["agent_did"],
                    to_did=fraud_did,
                    message_type="check_fraud",
                    body={"cart_data": cart_data, "amount": body.get("product_price", 0)}
                )
                signed_message = didcomm_msg.sign(merchant_keys["private_key"])
                
                # Send pre-signed message and get fraud result
                fraud_result = await A2AClient.send_message(signed_message)
                
                logger.info("[MERCHANT AGENT] ✓ Forwarded to fraud agent via A2A")
        except Exception as e:
            logger.error(f"[MERCHANT AGENT] Failed to forward: {e}")
        
        return {
            "status": "cart_created",
            "agent": "merchant",
            "cart_data": cart_data,
            "fraud_result": fraud_result
        }
    
    return {"status": "received", "agent": "merchant"}

@router.post("/agents/fraud/receive")
async def fraud_agent_receive(message: A2AMessageReceive):
    """Fraud agent receives A2A messages"""
    msg_type = message.get_message_type()
    logger.info(f"[FRAUD AGENT] Received A2A message: {msg_type}")
    
    # Verify message signature
    if message.jws or (hasattr(message, 'signature') and message.signature):
        from app.didcomm_messaging import DIDCommMessaging
        from app.crypto_utils import KeyManager
        from app.database import get_db_session
        from app.models import Agent
        
        session = get_db_session()
        try:
            sender_did = message.get_from_did()
            sender_agent = session.query(Agent).filter_by(did=sender_did).first()
            
            if not sender_agent:
                raise HTTPException(401, f"Unknown sender DID: {sender_did}")
            
            sender_public_key = KeyManager.load_public_key(sender_agent.public_key)
            
            if not DIDCommMessaging.verify_signed_message(message.dict(), sender_public_key):
                raise HTTPException(401, "Invalid message signature")
            
            logger.info(f"[FRAUD AGENT] ✓ Signature verified from {sender_did[:30]}...")
        finally:
            session.close()
    
    if msg_type == "check_fraud":
        from app.a2a_client import A2AClient
        from app.agent.agent_key_loader import load_agent_keys
        
        # Run fraud check
        amount = message.body.get("amount", 0)
        risk_score = 0.1 if amount < 500 else 0.3
        
        fraud_result = {
            "risk_score": risk_score,
            "recommendation": "APPROVE" if risk_score < 0.7 else "REVIEW"
        }
        
        # Forward to payment agent via A2A
        payment_result = {}
        try:
            from app.didcomm_messaging import DIDCommMessage
            
            fraud_keys = load_agent_keys("system_fraud_agent")
            payment_agents = await A2AClient.discover_agents(agent_type="payment_network")
            
            if payment_agents:
                payment_did = payment_agents[0]["did"]
                
                # Sign message locally (private key never leaves this agent)
                didcomm_msg = DIDCommMessage.create(
                    from_did=fraud_keys["agent_did"],
                    to_did=payment_did,
                    message_type="authorize_payment",
                    body={**message.body, "fraud_approved": True}
                )
                signed_message = didcomm_msg.sign(fraud_keys["private_key"])
                
                # Send pre-signed message and get payment result
                payment_result = await A2AClient.send_message(signed_message)
                
                logger.info("[FRAUD AGENT] ✓ Forwarded to payment agent via A2A")
        except Exception as e:
            logger.error(f"[FRAUD AGENT] Failed to forward: {e}")
        
        return {
            "status": "fraud_checked",
            "agent": "fraud",
            "fraud_result": fraud_result,
            "payment_result": payment_result
        }
    
    return {"status": "received", "agent": "fraud"}

@router.post("/agents/payment/receive")
async def payment_agent_receive(message: A2AMessageReceive):
    """Payment network agent receives A2A messages"""
    msg_type = message.get_message_type()
    logger.info(f"[PAYMENT AGENT] Received A2A message: {msg_type}")
    
    # Verify message signature
    if message.jws or (hasattr(message, 'signature') and message.signature):
        from app.didcomm_messaging import DIDCommMessaging
        from app.crypto_utils import KeyManager
        from app.database import get_db_session
        from app.models import Agent
        
        session = get_db_session()
        try:
            sender_did = message.get_from_did()
            sender_agent = session.query(Agent).filter_by(did=sender_did).first()
            
            if not sender_agent:
                raise HTTPException(401, f"Unknown sender DID: {sender_did}")
            
            sender_public_key = KeyManager.load_public_key(sender_agent.public_key)
            
            if not DIDCommMessaging.verify_signed_message(message.dict(), sender_public_key):
                raise HTTPException(401, "Invalid message signature")
            
            logger.info(f"[PAYMENT AGENT] ✓ Signature verified from {sender_did[:30]}...")
        finally:
            session.close()
    
    if msg_type == "authorize_payment":
        import time
        import random
        
        # Simulate payment authorization
        txn_id = f"txn_{int(time.time())}_{random.randint(1000, 9999)}"
        
        return {
            "status": "authorized",
            "agent": "payment_network",
            "authorization": {
                "authCode": "A2A_" + str(random.randint(100000, 999999)),
                "transactionID": txn_id,
                "amount": message.body.get("amount", 0)
            }
        }
    
    return {"status": "received", "agent": "payment_network"}
