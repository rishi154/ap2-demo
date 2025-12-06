"""Fraud Detection Agent - Analyzes transactions for fraud patterns"""
from typing import TypedDict, List
from langgraph.graph import StateGraph, END
import json
import os
import logging
from dotenv import load_dotenv
from google.cloud import aiplatform
from vertexai.preview.generative_models import GenerativeModel

load_dotenv()
logger = logging.getLogger(__name__)

# Initialize Vertex AI
project_id = os.getenv("GOOGLE_PROJECT_ID")
location = os.getenv("GOOGLE_LOCATION", "us-central1")
model_name = os.getenv("MODEL", "gemini-pro")

aiplatform.init(project=project_id, location=location)
model = GenerativeModel(model_name)

class FraudState(TypedDict):
    transaction_id: str
    user_id: str
    merchant_id: str
    amount: float
    modality: str
    cart_mandate_id: str
    user_history: List[dict]
    
    # Analysis results
    risk_score: float
    risk_factors: List[str]
    recommendation: str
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

def analyze_behavior(state: FraudState) -> FraudState:
    """Analyze user behavior patterns"""
    logger.info(f"[FRAUD] Analyzing behavior for user {state['user_id']}")
    
    prompt = f"""Analyze this transaction for fraud risk:

User: {state['user_id']}
Amount: ${state['amount']}
Modality: {state['modality']}
History: {len(state['user_history'])} past transactions

Return JSON with: {{risk_score: 0-1, factors: [list of concerns]}}

Respond with ONLY the JSON object."""
    
    try:
        response = call_llm(prompt)
        analysis = json.loads(response)
        state['risk_score'] = analysis.get('risk_score', 0.1)
        state['risk_factors'] = analysis.get('factors', [])
        state['steps'].append({"step": "analyze_behavior", "result": f"Risk: {state['risk_score']}", "status": "success"})
        logger.info(f"[FRAUD] Behavior analyzed: risk={state['risk_score']}")
    except Exception as e:
        logger.error(f"[FRAUD] Behavior analysis failed: {e}")
        state['risk_score'] = 0.1
        state['risk_factors'] = []
        state['steps'].append({"step": "analyze_behavior", "result": "Default low risk", "status": "fallback"})
    
    return state

def check_patterns(state: FraudState) -> FraudState:
    """Check for known fraud patterns"""
    logger.info(f"[FRAUD] Checking fraud patterns")
    
    # Verify cart mandate exists (if cart_mandate_id provided)
    cart_mandate_id = state.get('cart_mandate_id')
    if cart_mandate_id:
        from app.mandate_storage import MandateStorage
        if not MandateStorage.verify_cart_mandate_exists(cart_mandate_id):
            logger.error(f"[FRAUD] Cart mandate not found: {cart_mandate_id}")
            state['risk_score'] += 0.5
            state['risk_factors'].append("Cart mandate missing")
    
    # Pattern checks
    patterns = []
    
    if state['amount'] > 500:
        patterns.append("High transaction amount")
        state['risk_score'] += 0.15
    
    if state['modality'] == 'human_not_present':
        patterns.append("Autonomous agent transaction")
        state['risk_score'] += 0.05
    
    if len(state['user_history']) == 0:
        patterns.append("New user - no history")
        state['risk_score'] += 0.05
    
    state['risk_factors'].extend(patterns)
    state['steps'].append({"step": "check_patterns", "result": f"{len(patterns)} patterns found", "status": "success"})
    logger.info(f"[FRAUD] Patterns checked: {len(patterns)} flags")
    
    return state

def make_decision(state: FraudState) -> FraudState:
    """Make final fraud decision"""
    logger.info(f"[FRAUD] Making decision")
    
    threshold = float(os.getenv("FRAUD_THRESHOLD", "0.7"))
    
    if state['risk_score'] < threshold:
        state['recommendation'] = "APPROVE"
        state['status'] = "approved"
    else:
        state['recommendation'] = "REVIEW"
        state['status'] = "flagged"
    
    state['steps'].append({
        "step": "make_decision",
        "result": f"{state['recommendation']} (score: {state['risk_score']:.2f})",
        "status": "success"
    })
    
    logger.info(f"[FRAUD] Decision: {state['recommendation']} (risk={state['risk_score']:.2f})")
    
    # Audit log
    from app.audit_logger import AuditLogger
    AuditLogger.log(
        action="fraud_check_completed",
        entity_type="transaction",
        entity_id=state['transaction_id'],
        details={
            "recommendation": state['recommendation'],
            "risk_score": state['risk_score'],
            "risk_factors": state['risk_factors'],
            "user_id": state['user_id'],
            "amount": state['amount']
        }
    )
    
    return state

def create_fraud_agent():
    workflow = StateGraph(FraudState)
    
    workflow.add_node("behavior", analyze_behavior)
    workflow.add_node("patterns", check_patterns)
    workflow.add_node("decision", make_decision)
    
    workflow.set_entry_point("behavior")
    workflow.add_edge("behavior", "patterns")
    workflow.add_edge("patterns", "decision")
    workflow.add_edge("decision", END)
    
    return workflow.compile()

fraud_agent = create_fraud_agent()

async def run_fraud_agent(transaction_id: str, user_id: str, merchant_id: str, amount: float, modality: str, cart_mandate_id: str = None):
    initial_state = {
        "transaction_id": transaction_id,
        "user_id": user_id,
        "merchant_id": merchant_id,
        "amount": amount,
        "modality": modality,
        "cart_mandate_id": cart_mandate_id,
        "user_history": [],  # Would fetch from DB in production
        "risk_score": 0.0,
        "risk_factors": [],
        "recommendation": "",
        "status": "analyzing",
        "steps": []
    }
    
    logger.info(f"[FRAUD AGENT] Starting analysis for transaction {transaction_id}")
    final_state = fraud_agent.invoke(initial_state)
    logger.info(f"[FRAUD AGENT] Completed: {final_state['recommendation']}")
    
    return final_state
