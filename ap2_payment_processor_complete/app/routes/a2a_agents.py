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
from app.config import settings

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
    
    logger.info("\n" + "="*80)
    logger.info("🏪 [MERCHANT AGENT] RECEIVED A2A MESSAGE")
    logger.info("="*80)
    logger.info(f"📥 From: {message.get('from', 'Unknown')[:50]}...")
    logger.info(f"📋 Type: '{message.get('type', 'Unknown')}'")
    logger.info(f"🔍 Type comparison: '{message.get('type')}' == 'create_cart' ? {message.get('type') == 'create_cart'}")
    logger.info("="*80)
    
    # Verify message
    session = get_db_session()
    try:
        sender = session.query(Agent).filter_by(did=message["from"]).first()
        if not sender:
            logger.error("❌ Unknown sender DID")
            raise HTTPException(401, "Unknown sender")
        
        sender_public_key = KeyManager.load_public_key(sender.public_key)
        if not A2AMessaging.verify_message(message, sender_public_key):
            logger.error("❌ Invalid message signature")
            raise HTTPException(401, "Invalid signature")
        
        logger.info("✅ Message signature verified")
    finally:
        session.close()
    
    # Handle message types
    if message["type"] in ["create_cart", "https://didcomm.org/ap2/1.0/cart-create"]:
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
        
        logger.info("\n🔄 [MERCHANT AGENT] Forwarding to Fraud Agent...")
        logger.info(f"📤 To: {load_agent_keys(fraud_agent_id)['agent_did'][:50]}...")
        logger.info(f"📋 Type: check_fraud")
        
        # Send to fraud agent (synchronous)
        import httpx
        
        fraud_result = None
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"http://localhost:{settings.PORT}/api/v1/agents/fraud/receive",
                    json={"message": fraud_message}
                )
                fraud_result = response.json()
                logger.info(f"✅ [MERCHANT AGENT] Fraud agent responded: {response.status_code}")
                logger.info(f"📊 [MERCHANT AGENT] Fraud result: {fraud_result.get('status', 'unknown')}")
        except Exception as e:
            logger.error(f"❌ [MERCHANT AGENT] Fraud call error: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {
                "status": "fraud_check_failed",
                "cart_data": result["cart_data"],
                "error": str(e)
            }
        
        logger.info("✅ [MERCHANT AGENT] Cart created and fraud check completed\n")
        
        return {
            "status": "cart_created",
            "cart_data": result["cart_data"],
            "fraud_result": fraud_result
        }
    
    return {"status": "unknown_message_type"}

@router.post("/agents/fraud/receive")
async def fraud_agent_receive(request: A2AMessageRequest):
    """Fraud agent A2A endpoint"""
    message = request.message
    
    logger.info("\n" + "="*80)
    logger.info("🕵️ [FRAUD AGENT] RECEIVED A2A MESSAGE")
    logger.info("="*80)
    logger.info(f"📥 From: {message.get('from', 'Unknown')[:50]}...")
    logger.info(f"📋 Type: {message.get('type', 'Unknown')}")
    logger.info("="*80)
    
    # Verify message
    session = get_db_session()
    try:
        sender = session.query(Agent).filter_by(did=message["from"]).first()
        if not sender:
            logger.error("❌ Unknown sender DID")
            raise HTTPException(401, "Unknown sender")
        
        sender_public_key = KeyManager.load_public_key(sender.public_key)
        if not A2AMessaging.verify_message(message, sender_public_key):
            logger.error("❌ Invalid message signature")
            raise HTTPException(401, "Invalid signature")
        
        logger.info("✅ Message signature verified")
    finally:
        session.close()
    
    # Handle message types
    if message["type"] in ["check_fraud", "https://didcomm.org/ap2/1.0/fraud-check"]:
        body = message["body"]
        result = await run_fraud_agent(
            transaction_id=f"txn_{body.get('user_id', 'unknown')[:8]}",
            user_id=body.get("user_id"),
            merchant_id=body.get("merchant_id"),
            amount=body.get("amount"),
            modality="human_present"
        )
        
        logger.info(f"📊 Risk Score: {result['risk_score']}")
        logger.info(f"🚦 Decision: {result['recommendation']}")
        
        if result["recommendation"] == "APPROVE":
            logger.info("✅ Fraud check PASSED - Proceeding to payment\n")
            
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
            
            logger.info("🔄 [FRAUD AGENT] Forwarding to Payment Agent...")
            logger.info(f"📤 To: {load_agent_keys(payment_agent_id)['agent_did'][:50]}...")
            logger.info(f"📋 Type: authorize_payment")
            
            # Send to payment agent (synchronous)
            import httpx
            
            payment_result = None
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    response = await client.post(
                        f"http://localhost:{settings.PORT}/api/v1/agents/payment/receive",
                        json={"message": payment_message}
                    )
                    payment_result = response.json()
                    logger.info(f"✅ [FRAUD AGENT] Payment agent responded: {response.status_code}")
                    logger.info(f"💳 [FRAUD AGENT] Payment result: {payment_result.get('status', 'unknown')}")
            except Exception as e:
                logger.error(f"❌ [FRAUD AGENT] Payment call error: {e}")
                import traceback
                logger.error(traceback.format_exc())
                return {
                    "status": "approved",
                    "risk_score": result["risk_score"],
                    "payment_status": "failed",
                    "error": str(e)
                }
            
            logger.info("✅ [FRAUD AGENT] Payment authorization completed\n")
            
            return {
                "status": "approved",
                "risk_score": result["risk_score"],
                "payment_result": payment_result
            }
        else:
            logger.error(f"❌ [FRAUD AGENT] Transaction BLOCKED - High fraud risk\n")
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
    
    logger.info("\n" + "="*80)
    logger.info("💳 [PAYMENT AGENT] RECEIVED A2A MESSAGE")
    logger.info("="*80)
    logger.info(f"📥 From: {message.get('from', 'Unknown')[:50]}...")
    logger.info(f"📋 Type: {message.get('type', 'Unknown')}")
    logger.info("="*80)
    
    # Verify message
    session = get_db_session()
    try:
        sender = session.query(Agent).filter_by(did=message["from"]).first()
        if not sender:
            logger.error("❌ Unknown sender DID")
            raise HTTPException(401, "Unknown sender")
        
        sender_public_key = KeyManager.load_public_key(sender.public_key)
        if not A2AMessaging.verify_message(message, sender_public_key):
            logger.error("❌ Invalid message signature")
            raise HTTPException(401, "Invalid signature")
        
        logger.info("✅ Message signature verified")
    finally:
        session.close()
    
    # Handle message types
    if message["type"] in ["authorize_payment", "https://didcomm.org/ap2/1.0/payment-authorize"]:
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
        
        logger.info("\n🏦 [PAYMENT AGENT] Calling Global Payments API...")
        logger.info(f"💵 Amount: ${body.get('amount')}")
        logger.info(f"💳 Card: visa_4111")
        logger.info(f"📊 Status: {result['status']}")
        
        if result['status'] == 'authorized':
            logger.info(f"✅ Payment AUTHORIZED")
            logger.info(f"🎫 Auth Code: {result.get('authorization_result', {}).get('authCode', 'N/A')}")
            logger.info(f"🆔 Transaction ID: {result.get('authorization_result', {}).get('transactionID', 'N/A')}")
        else:
            logger.error(f"❌ Payment DECLINED")
        
        logger.info("✅ [PAYMENT AGENT] Processing complete\n")
        
        return {
            "status": result["status"],
            "authorization": result.get("authorization_result", {}),
            "network": result.get("network")
        }
    
    return {"status": "unknown_message_type"}
