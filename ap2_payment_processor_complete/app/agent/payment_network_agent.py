"""Payment Network Agent - Routes transactions to appropriate payment networks"""
from typing import TypedDict, List
from langgraph.graph import StateGraph, END
import json
import os
import logging
from dotenv import load_dotenv
from google.cloud import aiplatform
from vertexai.preview.generative_models import GenerativeModel
from app.services.global_payments import global_payments

load_dotenv()
logger = logging.getLogger(__name__)

# Initialize Vertex AI
project_id = os.getenv("GOOGLE_PROJECT_ID")
location = os.getenv("GOOGLE_LOCATION", "us-central1")
model_name = os.getenv("MODEL", "gemini-pro")

aiplatform.init(project=project_id, location=location)
model = GenerativeModel(model_name)

class PaymentNetworkState(TypedDict):
    transaction_id: str
    amount: float
    currency: str
    credential_ref: str
    merchant_id: str
    product_name: str
    product_id: str
    payment_mandate_id: str
    
    # Routing results
    network: str  # 'visa', 'mastercard', 'amex'
    endpoint: str
    routing_decision: dict
    authorization_result: dict
    status: str
    steps: List[dict]

def call_llm(prompt: str) -> str:
    response = model.generate_content(prompt)
    text = response.text.strip()
    if text.startswith('```'):
        lines = text.split('\n')
        text = '\n'.join(lines[1:-1]) if len(lines) > 2 else text
        text = text.replace('```json', '').replace('```', '').strip()
    return text

def route_network(state: PaymentNetworkState) -> PaymentNetworkState:
    """Route to payment processor"""
    logger.info(f"[PAYMENT NETWORK] Routing transaction {state['transaction_id']}")
    
    # Identify card network for record keeping
    credential = state['credential_ref'].lower()
    if 'visa' in credential:
        card_network = 'VISA'
    elif 'mastercard' in credential or 'mc' in credential:
        card_network = 'Mastercard'
    elif 'amex' in credential:
        card_network = 'Amex'
    else:
        card_network = 'VISA'  # Default
    
    processor = 'Global Payments'
    endpoint = os.getenv("GLOBAL_PAYMENTS_GATEWAY_URL", "https://stagegw.transnox.com/servlets/Transnox_API_server")
    
    state['network'] = card_network
    state['endpoint'] = endpoint
    state['routing_decision'] = {
        "card_network": card_network,
        "processor": processor,
        "endpoint": endpoint,
        "reason": f"Card type: {card_network}, Processor handles network routing"
    }
    
    state['steps'].append({
        "step": "route_to_processor",
        "result": f"Routed to {processor} (Card: {card_network})",
        "status": "success"
    })
    
    logger.info(f"[PAYMENT NETWORK] Routed to {processor} for {card_network} card")
    
    return state

def optimize_routing(state: PaymentNetworkState) -> PaymentNetworkState:
    """Optimize routing based on fees, success rates"""
    logger.info(f"[PAYMENT NETWORK] Optimizing routing")
    
    prompt = f"""Analyze payment routing optimization:

Network: {state['network']}
Amount: ${state['amount']}
Currency: {state['currency']}

Consider: transaction fees, success rates, processing time.
Return JSON with: {{optimized: bool, alternative_network: string, reason: string}}

Respond with ONLY the JSON object."""
    
    try:
        response = call_llm(prompt)
        optimization = json.loads(response)
        
        if optimization.get('optimized') and optimization.get('alternative_network'):
            logger.info(f"[PAYMENT NETWORK] Optimization suggests: {optimization['alternative_network']}")
            state['routing_decision']['optimization'] = optimization
        
        state['steps'].append({"step": "optimize_routing", "result": "Routing optimized", "status": "success"})
    except Exception as e:
        logger.error(f"[PAYMENT NETWORK] Optimization failed: {e}")
        state['steps'].append({"step": "optimize_routing", "result": "Used default routing", "status": "fallback"})
    
    return state

def authorize_payment(state: PaymentNetworkState) -> PaymentNetworkState:
    """Send authorization request to payment network"""
    logger.info(f"[PAYMENT NETWORK] Authorizing with {state['network'].upper()}")
    
    # Verify payment mandate exists
    payment_mandate_id = state.get('payment_mandate_id')
    if payment_mandate_id:
        from app.mandate_storage import MandateStorage
        if not MandateStorage.verify_payment_mandate_exists(payment_mandate_id):
            logger.error(f"[PAYMENT NETWORK] Payment mandate not found: {payment_mandate_id}")
            state['status'] = "declined"
            state['authorization_result'] = {
                "network": state['network'],
                "status": "declined",
                "error": "Payment mandate not found"
            }
            state['steps'].append({"step": "authorize_payment", "result": "Mandate verification failed", "status": "failed"})
            return state
        logger.info(f"[PAYMENT NETWORK] ✓ Payment mandate verified: {payment_mandate_id}")
    
    # Real Global Payments authorization
    try:
        tax_rate = float(os.getenv("DEFAULT_TAX_RATE", "0.01"))  # 1% for testing
        
        logger.info("\n" + "="*80)
        logger.info("🌐 [PAYMENT NETWORK] CALLING GLOBAL PAYMENTS API")
        logger.info("="*80)
        logger.info(f"🏦 Endpoint: {state['endpoint']}")
        logger.info(f"💵 Amount: ${state['amount']} {state['currency']}")
        logger.info(f"💳 Card Network: {state['network']}")
        logger.info(f"🏪 Merchant: {state['merchant_id']}")
        logger.info(f"📦 Product: {state.get('product_name', 'Product')}")
        logger.info(f"🔢 Transaction ID: {state['transaction_id']}")
        logger.info("="*80)
        
        gp_result = global_payments.authorize_sale(
            amount=state['amount'],
            currency=state['currency'],
            card_number=state.get('card_number', '4111111111111111'),
            exp_month=state.get('exp_month', '12'),
            exp_year=state.get('exp_year', '25'),
            cvv=state.get('cvv', '123'),
            product_name=state.get('product_name', 'Product'),
            product_code=state.get('product_id', 'PROD001'),
            quantity=1,
            tax_rate=tax_rate
        )
        
        logger.info("\n" + "="*80)
        logger.info("📡 [GLOBAL PAYMENTS] API RESPONSE RECEIVED")
        logger.info("="*80)
        logger.info(f"✅ Success: {gp_result['success']}")
        logger.info(f"📊 Status: {gp_result.get('status', 'N/A')}")
        logger.info(f"🔑 Response Code: {gp_result.get('response_code', 'N/A')}")
        if gp_result['success']:
            logger.info(f"🎫 Auth Code: {gp_result.get('authorization_code', 'N/A')}")
            logger.info(f"🆔 Transaction ID: {gp_result.get('transaction_id', 'N/A')}")
        else:
            logger.error(f"❌ Error: {gp_result.get('error', 'Unknown error')}")
        logger.info("="*80 + "\n")
        
        if gp_result['success']:
            auth_result = {
                "network": state['network'],
                "authorization_code": gp_result['authorization_code'],
                "transaction_id": gp_result['transaction_id'],
                "status": gp_result['status'],
                "processor_response": gp_result['response_code']
            }
            state['status'] = "authorized"
            logger.info(f"✅ [PAYMENT NETWORK] Authorization successful: {gp_result['transaction_id']}")
            
            # Audit log
            from app.audit_logger import AuditLogger
            AuditLogger.log(
                action="payment_authorized",
                entity_type="transaction",
                entity_id=state['transaction_id'],
                details={
                    "amount": state['amount'],
                    "network": state['network'],
                    "authorization_code": gp_result['authorization_code'],
                    "merchant_id": state['merchant_id']
                }
            )
        else:
            auth_result = {
                "network": state['network'],
                "status": "declined",
                "error": gp_result.get('error')
            }
            state['status'] = "declined"
            logger.error(f"❌ [PAYMENT NETWORK] Authorization failed: {gp_result.get('error')}")
            
            # Audit log
            from app.audit_logger import AuditLogger
            AuditLogger.log(
                action="payment_declined",
                entity_type="transaction",
                entity_id=state['transaction_id'],
                details={
                    "amount": state['amount'],
                    "network": state['network'],
                    "error": gp_result.get('error'),
                    "merchant_id": state['merchant_id']
                }
            )
    
    except Exception as e:
        logger.error("\n" + "="*80)
        logger.error(f"❌ [PAYMENT NETWORK] EXCEPTION DURING GPM CALL")
        logger.error("="*80)
        logger.error(f"Error Type: {type(e).__name__}")
        logger.error(f"Error Message: {str(e)}")
        logger.error("="*80 + "\n")
        auth_result = {
            "network": state['network'],
            "status": "error",
            "error": str(e)
        }
        state['status'] = "error"
    
    state['authorization_result'] = auth_result
    
    state['steps'].append({
        "step": "authorize_payment",
        "result": f"Status: {state['status']}",
        "status": "success" if state['status'] == "authorized" else "failed"
    })
    
    return state

def create_payment_network_agent():
    workflow = StateGraph(PaymentNetworkState)
    
    workflow.add_node("route", route_network)
    workflow.add_node("optimize", optimize_routing)
    workflow.add_node("authorize", authorize_payment)
    
    workflow.set_entry_point("route")
    workflow.add_edge("route", "optimize")
    workflow.add_edge("optimize", "authorize")
    workflow.add_edge("authorize", END)
    
    return workflow.compile()

payment_network_agent = create_payment_network_agent()

async def run_payment_network_agent(
    transaction_id: str,
    amount: float,
    currency: str,
    credential_ref: str,
    merchant_id: str,
    product_name: str = None,
    product_id: str = None,
    payment_mandate_id: str = None,
    card_number: str = None,   # from verified SD-JWT PaymentCredential
    exp_month: str = None,
    exp_year: str = None,
    cvv: str = None,
):
    initial_state = {
        "transaction_id": transaction_id,
        "amount": amount,
        "currency": currency,
        "credential_ref": credential_ref,
        "merchant_id": merchant_id,
        "product_name": product_name or "Product",
        "product_id": product_id or "PROD001",
        "payment_mandate_id": payment_mandate_id,
        # Card details from verified credential (fall back to test card if not provided)
        "card_number": card_number or "4111111111111111",
        "exp_month":   exp_month  or "12",
        "exp_year":    exp_year   or "25",
        "cvv":         cvv        or "123",
        "network": "",
        "endpoint": "",
        "routing_decision": {},
        "authorization_result": {},
        "status": "routing",
        "steps": []
    }
    
    logger.info(f"[PAYMENT NETWORK AGENT] Starting for transaction {transaction_id}")
    final_state = payment_network_agent.invoke(initial_state)
    logger.info(f"[PAYMENT NETWORK AGENT] Completed: {final_state['status']}")
    
    return final_state
