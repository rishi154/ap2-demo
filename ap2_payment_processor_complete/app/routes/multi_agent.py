"""Multi-Agent Orchestration API"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import logging

from app.agent.langgraph_agent import run_shopping_agent
from app.agent.merchant_agent import run_merchant_agent
from app.agent.fraud_agent import run_fraud_agent
from app.agent.payment_network_agent import run_payment_network_agent

router = APIRouter()
logger = logging.getLogger(__name__)

class MultiAgentRequest(BaseModel):
    user_id: str
    intent: str
    max_price: float
    auto_approve: bool = False

class AgentTestRequest(BaseModel):
    agent_type: str  # 'merchant', 'fraud', 'payment_network'
    data: dict

@router.post("/orchestrate")
async def orchestrate_agents(request: MultiAgentRequest):
    """Orchestrate all 4 agents for complete transaction flow"""
    
    logger.info(f"[ORCHESTRATOR] Starting multi-agent flow for user {request.user_id}")
    
    results = {
        "user_id": request.user_id,
        "agents": {},
        "status": "running"
    }
    
    try:
        # 1. Shopping Agent - User finds product
        logger.info("[ORCHESTRATOR] Step 1: Shopping Agent")
        shopping_result = await run_shopping_agent(
            request.user_id,
            request.intent,
            request.max_price,
            request.auto_approve
        )
        results["agents"]["shopping"] = {
            "status": shopping_result['status'],
            "product": shopping_result.get('selected_product', {}),
            "steps": shopping_result['steps']
        }
        
        if shopping_result['status'] != 'completed':
            raise Exception("Shopping agent failed")
        
        # 2. Merchant Agent - Verify inventory and create cart
        logger.info("[ORCHESTRATOR] Step 2: Merchant Agent")
        product = shopping_result['selected_product']
        merchant_result = await run_merchant_agent(
            merchant_id=product.get('merchant', 'merchant_demo_001'),
            product_ids=[product['id']],
            user_id=request.user_id,
            product_price=product['price']
        )
        results["agents"]["merchant"] = {
            "status": merchant_result['status'],
            "cart": merchant_result['cart_data'],
            "steps": merchant_result['steps']
        }
        
        # 3. Fraud Agent - Analyze transaction
        logger.info("[ORCHESTRATOR] Step 3: Fraud Detection Agent")
        fraud_result = await run_fraud_agent(
            transaction_id=shopping_result.get('transaction_id', 'txn_test'),
            user_id=request.user_id,
            merchant_id=product.get('merchant', 'merchant_demo_001'),
            amount=product['price'],
            modality='human_not_present' if request.auto_approve else 'human_present'
        )
        results["agents"]["fraud"] = {
            "status": fraud_result['status'],
            "risk_score": fraud_result['risk_score'],
            "recommendation": fraud_result['recommendation'],
            "steps": fraud_result['steps']
        }
        
        if fraud_result['recommendation'] != 'APPROVE':
            results["status"] = "flagged_for_review"
            return results
        
        # 4. Payment Network Agent - Process payment
        logger.info("[ORCHESTRATOR] Step 4: Payment Network Agent")
        try:
            payment_result = await run_payment_network_agent(
                transaction_id=shopping_result.get('transaction_id', 'txn_test'),
                amount=product['price'],
                currency='USD',
                credential_ref='visa_4111',
                merchant_id=product.get('merchant', 'merchant_demo_001'),
                product_name=product['name'],
                product_id=product['id']
            )
            results["agents"]["payment_network"] = {
                "status": payment_result['status'],
                "network": payment_result.get('network', 'unknown'),
                "authorization": payment_result.get('authorization_result', {}),
                "steps": payment_result.get('steps', [])
            }
            
            # Check if payment was actually authorized
            if payment_result['status'] != 'authorized':
                results["status"] = "failed"
                results["error"] = f"Payment authorization failed: {payment_result.get('authorization_result', {}).get('error', 'Unknown error')}"
                logger.error(f"[ORCHESTRATOR] Payment failed: {results['error']}")
                return results
                
        except Exception as payment_error:
            logger.error(f"[ORCHESTRATOR] Payment Network Agent failed: {str(payment_error)}")
            results["agents"]["payment_network"] = {
                "status": "error",
                "network": "unknown",
                "authorization": {"error": str(payment_error)},
                "steps": [{"step": "error", "result": str(payment_error), "status": "failed"}]
            }
            results["status"] = "failed"
            results["error"] = str(payment_error)
            return results
        
        results["status"] = "completed"
        results["final_result"] = {
            "product": product['name'],
            "price": product['price'],
            "transaction_id": payment_result['authorization_result'].get('transaction_id') or shopping_result.get('transaction_id'),
            "authorization_code": payment_result['authorization_result'].get('authorization_code')
        }
        
        logger.info(f"[ORCHESTRATOR] Multi-agent flow completed successfully")
        
    except Exception as e:
        logger.error(f"[ORCHESTRATOR] Flow failed: {str(e)}")
        results["status"] = "failed"
        results["error"] = str(e)
        raise HTTPException(status_code=500, detail=str(e))
    
    return results

@router.post("/test-agent")
async def test_individual_agent(request: AgentTestRequest):
    """Test individual agents"""
    
    try:
        if request.agent_type == "merchant":
            result = await run_merchant_agent(
                merchant_id=request.data.get('merchant_id', 'merchant_demo_001'),
                product_ids=request.data.get('product_ids', ['prod_001']),
                user_id=request.data.get('user_id', 'user_demo')
            )
        elif request.agent_type == "fraud":
            result = await run_fraud_agent(
                transaction_id=request.data.get('transaction_id', 'txn_test'),
                user_id=request.data.get('user_id', 'user_demo'),
                merchant_id=request.data.get('merchant_id', 'merchant_demo_001'),
                amount=request.data.get('amount', 100.0),
                modality=request.data.get('modality', 'human_present')
            )
        elif request.agent_type == "payment_network":
            result = await run_payment_network_agent(
                transaction_id=request.data.get('transaction_id', 'txn_test'),
                amount=request.data.get('amount', 100.0),
                currency=request.data.get('currency', 'USD'),
                credential_ref=request.data.get('credential_ref', 'visa_4111'),
                merchant_id=request.data.get('merchant_id', 'merchant_demo_001')
            )
        else:
            raise HTTPException(status_code=400, detail="Invalid agent type")
        
        return result
        
    except Exception as e:
        logger.error(f"Agent test failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
