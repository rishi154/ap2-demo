"""A2A Agent Endpoints"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any
import logging

from app.a2a_messaging import A2AMessaging, AgentRegistry
from app.agent.agent_key_loader import load_agent_keys
from app.crypto_utils import KeyManager
from app.database import get_db_session
from app.models import Agent

router = APIRouter()
logger = logging.getLogger(__name__)

class A2AMessageRequest(BaseModel):
    message: Dict[str, Any]

# Import agent functions
from app.agent.merchant_agent import run_merchant_agent
from app.agent.fraud_agent import run_fraud_agent
from app.agent.payment_network_agent import run_payment_network_agent

@router.post("/agents/shopping/receive")
async def shopping_agent_receive(request: A2AMessageRequest):
    """Shopping agent A2A endpoint"""
    message = request.message
    
    # Verify message
    session = get_db_session()
    try:
        sender = session.query(Agent).filter_by(did=message["from"]).first()
        if not sender:
            raise HTTPException(401, "Unknown sender")
        
        sender_public_key = KeyManager.load_public_key(sender.public_key)
        if not A2AMessaging.verify_message(message, sender_public_key):
            raise HTTPException(401, "Invalid signature")
    finally:
        session.close()
    
    logger.info(f"[SHOPPING AGENT] Received A2A message: {message['type']}")
    
    # Handle message types
    if message["type"] == "user_request":
        # This would trigger shopping agent workflow
        return {"status": "received", "agent": "shopping"}
    
    return {"status": "unknown_message_type"}

@router.post("/agents/merchant/receive")
async def merchant_agent_receive(request: A2AMessageRequest):
    """Merchant agent A2A endpoint"""
    message = request.message
    
    # Verify message
    session = get_db_session()
    try:
        sender = session.query(Agent).filter_by(did=message["from"]).first()
        if not sender:
            raise HTTPException(401, "Unknown sender")
        
        sender_public_key = KeyManager.load_public_key(sender.public_key)
        if not A2AMessaging.verify_message(message, sender_public_key):
            raise HTTPException(401, "Invalid signature")
    finally:
        session.close()
    
    logger.info(f"[MERCHANT AGENT] Received A2A message: {message['type']}")
    
    # Handle message types
    if message["type"] == "create_cart":
        body = message["body"]
        result = await run_merchant_agent(
            merchant_id=body.get("merchant_id", "system_merchant"),
            product_ids=body.get("product_ids", []),
            user_id=body.get("user_id"),
            product_price=body.get("product_price")
        )
        
        # Autonomously contact fraud agent
        fraud_agent_id = AgentRegistry.get_agent_by_type("fraud")
        merchant_keys = load_agent_keys("system_merchant_agent")
        
        fraud_message = A2AMessaging.create_message(
            from_did=merchant_keys["agent_did"],
            to_did=load_agent_keys(fraud_agent_id)["agent_did"],
            message_type="check_fraud",
            body={
                "cart_data": result["cart_data"],
                "user_id": body.get("user_id"),
                "merchant_id": body.get("merchant_id"),
                "amount": result["cart_data"]["total_price"]
            },
            private_key=merchant_keys["private_key"]
        )
        
        logger.info(f"[MERCHANT AGENT] Forwarding to fraud agent via A2A")
        
        # Send to fraud agent (fire-and-forget)
        import httpx
        import asyncio
        
        async def call_fraud_agent():
            async with httpx.AsyncClient(timeout=60.0) as client:
                try:
                    await client.post(
                        "http://localhost:8000/api/v1/agents/fraud/receive",
                        json={"message": fraud_message}
                    )
                except Exception as e:
                    logger.warning(f"[MERCHANT AGENT] Fraud call error: {e}")
        
        asyncio.create_task(call_fraud_agent())
        
        return {
            "status": "cart_created",
            "cart_data": result["cart_data"],
            "fraud_check": "initiated"
        }
    
    return {"status": "unknown_message_type"}

@router.post("/agents/fraud/receive")
async def fraud_agent_receive(request: A2AMessageRequest):
    """Fraud agent A2A endpoint"""
    message = request.message
    
    # Verify message
    session = get_db_session()
    try:
        sender = session.query(Agent).filter_by(did=message["from"]).first()
        if not sender:
            raise HTTPException(401, "Unknown sender")
        
        sender_public_key = KeyManager.load_public_key(sender.public_key)
        if not A2AMessaging.verify_message(message, sender_public_key):
            raise HTTPException(401, "Invalid signature")
    finally:
        session.close()
    
    logger.info(f"[FRAUD AGENT] Received A2A message: {message['type']}")
    
    # Handle message types
    if message["type"] == "check_fraud":
        body = message["body"]
        result = await run_fraud_agent(
            transaction_id=f"txn_{body.get('user_id', 'unknown')[:8]}",
            user_id=body.get("user_id"),
            merchant_id=body.get("merchant_id"),
            amount=body.get("amount"),
            modality="human_present"
        )
        
        if result["recommendation"] == "APPROVE":
            # Autonomously contact payment agent
            payment_agent_id = AgentRegistry.get_agent_by_type("payment_network")
            fraud_keys = load_agent_keys("system_fraud_agent")
            
            payment_message = A2AMessaging.create_message(
                from_did=fraud_keys["agent_did"],
                to_did=load_agent_keys(payment_agent_id)["agent_did"],
                message_type="authorize_payment",
                body={
                    "transaction_id": body.get("transaction_id", "txn_test"),
                    "amount": body.get("amount"),
                    "user_id": body.get("user_id"),
                    "merchant_id": body.get("merchant_id"),
                    "fraud_approved": True
                },
                private_key=fraud_keys["private_key"]
            )
            
            logger.info(f"[FRAUD AGENT] Forwarding to payment agent via A2A")
            
            # Send to payment agent (fire-and-forget)
            import httpx
            import asyncio
            
            async def call_payment_agent():
                async with httpx.AsyncClient(timeout=60.0) as client:
                    try:
                        await client.post(
                            "http://localhost:8000/api/v1/agents/payment/receive",
                            json={"message": payment_message}
                        )
                    except Exception as e:
                        logger.warning(f"[FRAUD AGENT] Payment call error: {e}")
            
            asyncio.create_task(call_payment_agent())
            
            return {
                "status": "approved",
                "risk_score": result["risk_score"],
                "payment_status": "initiated"
            }
        else:
            return {
                "status": "declined",
                "risk_score": result["risk_score"],
                "reason": "High fraud risk"
            }
    
    return {"status": "unknown_message_type"}

@router.post("/agents/payment/receive")
async def payment_agent_receive(request: A2AMessageRequest):
    """Payment agent A2A endpoint"""
    message = request.message
    
    # Verify message
    session = get_db_session()
    try:
        sender = session.query(Agent).filter_by(did=message["from"]).first()
        if not sender:
            raise HTTPException(401, "Unknown sender")
        
        sender_public_key = KeyManager.load_public_key(sender.public_key)
        if not A2AMessaging.verify_message(message, sender_public_key):
            raise HTTPException(401, "Invalid signature")
    finally:
        session.close()
    
    logger.info(f"[PAYMENT AGENT] Received A2A message: {message['type']}")
    
    # Handle message types
    if message["type"] == "authorize_payment":
        body = message["body"]
        result = await run_payment_network_agent(
            transaction_id=body.get("transaction_id"),
            amount=body.get("amount"),
            currency="USD",
            credential_ref="visa_4111",
            merchant_id=body.get("merchant_id"),
            product_name="Product",
            product_id="prod_001"
        )
        
        logger.info(f"[PAYMENT AGENT] Payment result: {result['status']}")
        
        return {
            "status": result["status"],
            "authorization": result.get("authorization_result", {}),
            "network": result.get("network")
        }
    
    return {"status": "unknown_message_type"}
