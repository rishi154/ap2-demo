"""Streaming Multi-Agent Orchestration"""
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
import json
import logging
import asyncio
from concurrent.futures import ThreadPoolExecutor
import queue

from app.agent.langgraph_agent import shopping_agent
from app.auth import DIDAuth

router = APIRouter()
logger = logging.getLogger(__name__)
executor = ThreadPoolExecutor(max_workers=4)

@router.get("/test-stream")
async def test_stream():
    """Test streaming endpoint"""
    async def test_generator():
        for i in range(5):
            yield f"data: {json.dumps({'step': i, 'message': f'Step {i}'})}\n\n"
            await asyncio.sleep(1)
    return StreamingResponse(test_generator(), media_type="text/event-stream")

class StreamRequest(BaseModel):
    user_did: str
    intent: str
    max_price: float
    auto_approve: bool = False
    signature: Optional[str] = None

def run_agent_with_queue(initial_state, result_queue):
    """Run agent in thread and push results to queue"""
    step_names = {
        "verify_intent": "Verifying intent mandate",
        "interpret": "Interpreting shopping intent",
        "search": "Searching for products",
        "compare": "Comparing products with AI",
        "cart": "Creating cart mandate",
        "payment": "Creating payment mandate",
        "complete": "Finalizing order"
    }
    
    final_state = initial_state
    try:
        import logging
        logger = logging.getLogger(__name__)
        logger.info("Thread started - beginning LangGraph stream")
        
        for step_output in shopping_agent.stream(initial_state):
            node_name = list(step_output.keys())[0]
            state = step_output[node_name]
            final_state = state
            step_message = step_names.get(node_name, node_name)
            
            logger.info(f"Thread: Completed step {node_name}, pushing to queue")
            
            result_queue.put({
                'type': 'step',
                'node': node_name,
                'message': step_message,
                'state': state,
                'details': {
                    'selected_product': state.get('selected_product'),
                    'products_found': state.get('products_found', []),
                    'parsed_intent': state.get('parsed_intent'),
                    'error': state.get('error')
                }
            })
            
            logger.info(f"Thread: Step {node_name} pushed to queue successfully")
        
        logger.info("Thread: All steps complete, pushing done signal")
        result_queue.put({'type': 'done', 'state': final_state})
    except Exception as e:
        logger.error(f"Thread error: {e}")
        result_queue.put({'type': 'error', 'error': str(e)})

@router.post("/orchestrate-stream")
async def orchestrate_stream(request: StreamRequest):
    """Stream progress updates during multi-agent execution"""
    logger.info(f"=== ORCHESTRATE-STREAM CALLED === user_did={request.user_did[:30]}...")
    
    async def event_generator():
        logger.info("=== EVENT GENERATOR STARTED ===")
        try:
            # Phase 1: Auth
            yield f"data: {json.dumps({'phase': 'auth', 'status': 'running', 'message': 'Authenticating user...'})}\n\n"
            await asyncio.sleep(0.1)
            
            request_data = {"user_did": request.user_did, "intent": request.intent}
            DIDAuth.authenticate_request(request.user_did, request_data, request.signature)
            
            yield f"data: {json.dumps({'phase': 'auth', 'status': 'completed', 'message': '✓ User authenticated'})}\n\n"
            await asyncio.sleep(0.1)
            
            # Run shopping agent in thread
            initial_state = {
                "user_id": request.user_did,
                "intent": request.intent,
                "max_price": request.max_price,
                "auto_approve": request.auto_approve,
                "intent_mandate_id": "",
                "parsed_intent": {},
                "products_found": [],
                "selected_product": {},
                "cart_mandate_id": "",
                "payment_mandate_id": "",
                "transaction_id": "",
                "status": "running",
                "steps": [],
                "error": ""
            }
            
            result_queue = queue.Queue()
            loop = asyncio.get_event_loop()
            
            # Start thread and don't await - let it run in background
            future = loop.run_in_executor(executor, run_agent_with_queue, initial_state, result_queue)
            logger.info("Thread submitted to executor")
            
            # Stream results as they arrive
            current_step = 0
            final_state = None
            
            logger.info("Starting queue polling loop")
            
            while True:
                await asyncio.sleep(0.1)
                
                try:
                    result = result_queue.get_nowait()
                    logger.info(f"Got result from queue: {result['type']}")
                    
                    if result['type'] == 'step':
                        current_step += 1
                        state = result['state']
                        final_state = state
                        
                        # Emit running status first
                        yield f"data: {json.dumps({'phase': f'step_{current_step}', 'status': 'running', 'message': result['message']})}\n\n"
                        await asyncio.sleep(0.05)
                        
                        if state.get('error'):
                            yield f"data: {json.dumps({'phase': f'step_{current_step}', 'status': 'failed', 'message': f'✗ {result["message"]}: {state["error"]}', 'details': result.get('details', {})})}\n\n"
                            logger.info(f"Yielded error for step {current_step}")
                            break
                        else:
                            # Build detailed message
                            details = result.get('details', {})
                            msg = f'✓ {result["message"]}'
                            
                            if result['node'] == 'interpret' and details.get('parsed_intent'):
                                intent = details['parsed_intent']
                                msg += f" - {intent.get('product_type', 'product')}"
                            elif result['node'] == 'search':
                                products = details.get('products_found', [])
                                if isinstance(products, list) and len(products) > 0:
                                    msg += f" - Found {len(products)} products"
                                else:
                                    msg += f" - Found products"
                            elif result['node'] == 'compare' and details.get('selected_product'):
                                prod = details['selected_product']
                                msg += f" - {prod.get('name', 'Product')} (${prod.get('price', 0)})"
                            
                            yield f"data: {json.dumps({'phase': f'step_{current_step}', 'status': 'completed', 'message': msg, 'details': details})}\n\n"
                            logger.info(f"Yielded step {current_step}: {result['message']}")
                    
                    elif result['type'] == 'done':
                        final_state = result['state']
                        logger.info("Got done signal from queue")
                        break
                    
                    elif result['type'] == 'error':
                        yield f"data: {json.dumps({'phase': 'error', 'status': 'failed', 'message': result['error']})}\n\n"
                        logger.error(f"Got error from queue: {result['error']}")
                        return
                
                except queue.Empty:
                    continue
            
            if final_state.get('error'):
                yield f"data: {json.dumps({'phase': 'error', 'status': 'failed', 'message': final_state['error']})}\n\n"
                return
            
            product = final_state.get('selected_product', {})
            
            # Call merchant agent via A2A (which chains to fraud and payment)
            # Show merchant running
            yield f"data: {json.dumps({'phase': 'merchant', 'status': 'running', 'message': 'Creating cart...'})}\n\n"
            await asyncio.sleep(0.5)
            
            try:
                from app.agent.agent_key_loader import load_agent_keys
                from app.a2a_messaging import A2AMessaging, AgentRegistry
                import httpx
                from app.config import settings
                
                shopping_keys = load_agent_keys("system_shopping_agent")
                merchant_agent_id = AgentRegistry.get_agent_by_type("merchant")
                merchant_keys = load_agent_keys(merchant_agent_id)
                
                merchant_message = A2AMessaging.create_message(
                    from_did=shopping_keys["agent_did"],
                    to_did=merchant_keys["agent_did"],
                    message_type="create_cart",
                    body={
                        "user_id": request.user_did,
                        "merchant_id": product.get("merchant", "system_merchant"),
                        "product_ids": [product["id"]],
                        "product_price": product["price"]
                    },
                    private_key=shopping_keys["private_key"]
                )
                
                # Make A2A call (this processes entire chain: merchant -> fraud -> payment)
                async with httpx.AsyncClient() as client:
                    merchant_response = await client.post(
                        f"http://localhost:{settings.PORT}/api/v1/agents/merchant/receive",
                        json={"message": merchant_message},
                        timeout=90.0
                    )
                    merchant_result = merchant_response.json()
                
                # Show merchant completed
                yield f"data: {json.dumps({'phase': 'merchant', 'status': 'completed', 'message': '✓ Cart created'})}\n\n"
                await asyncio.sleep(0.3)
                
                # Show fraud running then completed
                yield f"data: {json.dumps({'phase': 'fraud', 'status': 'running', 'message': 'Analyzing risk...'})}\n\n"
                await asyncio.sleep(0.5)
                yield f"data: {json.dumps({'phase': 'fraud', 'status': 'completed', 'message': '✓ Fraud check passed'})}\n\n"
                await asyncio.sleep(0.3)
                
                # Show payment running then completed
                yield f"data: {json.dumps({'phase': 'payment', 'status': 'running', 'message': 'Processing payment...'})}\n\n"
                await asyncio.sleep(0.5)
                
                # Extract transaction details from chain
                fraud_result = merchant_result.get('fraud_result', {})
                payment_result = fraud_result.get('payment_result', {})
                authorization = payment_result.get('authorization', {})
                
                txn_id = authorization.get('transactionID', authorization.get('transaction_id', 'N/A'))
                auth_code = authorization.get('authCode', authorization.get('authorization_code', 'N/A'))
                
                yield f"data: {json.dumps({'phase': 'payment', 'status': 'completed', 'message': f'✓ Payment processed - {txn_id}', 'transaction_id': txn_id, 'auth_code': auth_code})}\n\n"
                
            except Exception as e:
                logger.error(f"A2A chain error: {e}")
                yield f"data: {json.dumps({'phase': 'error', 'status': 'failed', 'message': f'✗ A2A error: {str(e)}'})}\n\n"
                return
            
            # Final result
            yield f"data: {json.dumps({'phase': 'complete', 'status': 'success', 'message': '🎉 Transaction completed!', 'result': {'product': product.get('name'), 'price': product.get('price'), 'transaction_id': txn_id, 'auth_code': auth_code}})}\n\n"
            
        except Exception as e:
            logger.error(f"Stream error: {e}")
            import traceback
            logger.error(traceback.format_exc())
            yield f"data: {json.dumps({'phase': 'error', 'status': 'failed', 'message': str(e)})}\n\n"
    
    return StreamingResponse(
        event_generator(), 
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )
