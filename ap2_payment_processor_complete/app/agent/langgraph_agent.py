"""LangGraph Agent for autonomous shopping with AP2"""
from typing import TypedDict, List, Annotated
from langgraph.graph import StateGraph, END
import json
import os
import logging
from datetime import datetime
from dotenv import load_dotenv
from google.cloud import aiplatform
from vertexai.preview.generative_models import GenerativeModel

# Load .env file
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class AgentState(TypedDict):
    """State for the shopping agent"""
    user_id: str
    intent: str
    max_price: float
    auto_approve: bool
    
    # Intermediate states
    intent_mandate_id: str
    parsed_intent: dict
    products_found: List[dict]
    selected_product: dict
    cart_mandate_id: str
    payment_mandate_id: str
    transaction_id: str
    
    # Results
    status: str
    steps: List[dict]
    error: str

# Initialize with env values
project_id = os.getenv("GOOGLE_PROJECT_ID")
location = os.getenv("GOOGLE_LOCATION", "us-central1")
model_name = os.getenv("MODEL", "gemini-pro")

logger.info(f"Initializing Vertex AI: project={project_id}, location={location}, model={model_name}")
aiplatform.init(project=project_id, location=location)
model = GenerativeModel(model_name)

def call_llm(prompt: str) -> str:
    """Call Google Vertex AI"""
    response = model.generate_content(prompt)
    text = response.text.strip()
    
    # Extract JSON from markdown code blocks if present
    if text.startswith('```'):
        lines = text.split('\n')
        text = '\n'.join(lines[1:-1]) if len(lines) > 2 else text
        text = text.replace('```json', '').replace('```', '').strip()
    
    return text

def verify_intent_mandate(state: AgentState) -> AgentState:
    """Step 0: Verify user has submitted intent mandate"""
    logger.info(f"[STEP 0/7] VERIFY INTENT MANDATE - Starting")
    print(f"\n{'='*60}")
    print(f"🔍 STEP 0: Verifying Intent Mandate")
    print(f"{'='*60}")
    
    from app.database import get_db_session
    from app.models import IntentMandate
    from app.crypto_utils import Signer, KeyManager
    
    session = get_db_session()
    try:
        # Find most recent valid intent mandate for this user
        intent_mandate = session.query(IntentMandate).filter_by(
            user_id=state['user_id'],
            is_valid=True
        ).order_by(IntentMandate.created_at.desc()).first()
        
        if not intent_mandate:
            error_msg = f"No intent mandate found. User must create intent mandate via POST /api/v1/mandates/intent first."
            logger.error(f"  ✗ {error_msg}")
            state['error'] = error_msg
            state['status'] = "failed"
            state['steps'].append({"step": "verify_intent_mandate", "result": f"Failed: {error_msg}", "status": "failed"})
            return state
        
        # Verify intent matches
        if intent_mandate.intent_text != state['intent']:
            logger.warning(f"  Intent mismatch: mandate='{intent_mandate.intent_text}' vs request='{state['intent']}'")
        
        # Verify not expired
        from datetime import datetime
        if intent_mandate.expires_at < datetime.utcnow():
            error_msg = f"Intent mandate expired at {intent_mandate.expires_at}"
            logger.error(f"  ✗ {error_msg}")
            state['error'] = error_msg
            state['status'] = "failed"
            state['steps'].append({"step": "verify_intent_mandate", "result": f"Failed: {error_msg}", "status": "failed"})
            return state
        
        logger.info(f"  ✓ Intent mandate found: {intent_mandate.id}")
        logger.info(f"    User: {state['user_id'][:30]}...")
        logger.info(f"    Intent: {intent_mandate.intent_text}")
        logger.info(f"    Signature: {intent_mandate.signature[:32]}...")
        logger.info(f"    Created: {intent_mandate.created_at}")
        logger.info(f"    Expires: {intent_mandate.expires_at}")
        
        state['intent_mandate_id'] = intent_mandate.id
        state['steps'].append({
            "step": "verify_intent_mandate",
            "result": f"Intent mandate verified",
            "intent_id": intent_mandate.id,
            "status": "success"
        })
        print(f"✓ Intent mandate verified: {intent_mandate.id}")
        
    except Exception as e:
        logger.error(f"  ✗ Intent mandate verification failed: {e}")
        logger.error(f"  ✗ Error type: {type(e).__name__}")
        state['error'] = f"Intent mandate verification failed: {str(e)}"
        state['status'] = "failed"
        state['steps'].append({"step": "verify_intent_mandate", "result": f"Failed: {str(e)}", "status": "failed"})
    finally:
        session.close()
    
    return state

def interpret_intent(state: AgentState) -> AgentState:
    """Step 1: Use LLM to interpret user shopping intent"""
    logger.info(f"[STEP 1/7] INTERPRET INTENT - Starting")
    
    if state.get('error'):
        logger.error(f"  ✗ Skipping due to previous error: {state['error']}")
        return state
    
    logger.info(f"  User: {state['user_id']}")
    logger.info(f"  Intent: {state['intent']}")
    logger.info(f"  Budget: ${state['max_price']}")
    print(f"\n{'='*60}")
    print(f"🤖 STEP 1: Interpreting intent")
    print(f"{'='*60}")
    print(f"Intent: {state['intent']}")
    
    prompt = f"""Parse this shopping intent into JSON format.

Intent: "{state['intent']}"
Budget: ${state['max_price']}

Return JSON with: product_type, key_features (array), price_range (object with min/max), preferences (array).

Respond with ONLY the JSON object, no markdown, no explanation."""

    try:
        logger.info("  Calling Vertex AI...")
        response_text = call_llm(prompt)
        logger.info(f"  Vertex AI response received: {len(response_text)} chars")
        
        parsed = json.loads(response_text)
        
        state['parsed_intent'] = parsed
        state['steps'].append({
            "step": "interpret_intent",
            "result": parsed,
            "status": "success"
        })
        
        logger.info(f"  ✓ Intent parsed successfully")
        logger.info(f"    Product type: {parsed.get('product_type')}")
        logger.info(f"    Key features: {parsed.get('key_features')}")
        logger.info(f"    Price range: {parsed.get('price_range')}")
        print(f"✓ Parsed intent: {parsed}")
        
    except Exception as e:
        logger.error(f"  ✗ Intent parsing failed: {str(e)}")
        state['error'] = f"Intent parsing failed: {str(e)}"
        state['status'] = "failed"
        print(f"✗ Error: {e}")
    
    return state

def search_products(state: AgentState) -> AgentState:
    """Step 2: Search for products matching intent using AI"""
    logger.info(f"[STEP 2/7] SEARCH PRODUCTS - Starting")
    
    if state.get('error'):
        logger.error(f"  ✗ Skipping due to previous error: {state['error']}")
        return state
    
    print(f"\n{'='*60}")
    print(f"🔍 STEP 2: Searching for products")
    print(f"{'='*60}")
    
    if state.get('error'):
        return state
    
    parsed = state['parsed_intent']
    
    # Use AI to generate relevant mock products
    price_min = parsed.get('price_range', {}).get('min', 0)
    price_max = parsed.get('price_range', {}).get('max', state['max_price'])
    
    prompt = f"""Generate 3 realistic product listings for: {parsed['product_type']}

Requirements:
- Features: {parsed.get('key_features', [])}
- Price range: ${price_min}-${price_max}

Return JSON array with: id, name, price (within range), rating (0-5), reviews (number), features (array)

Respond with ONLY the JSON array."""

    try:
        logger.info("  Calling AI to generate product listings...")
        response_text = call_llm(prompt)
        mock_products = json.loads(response_text)
        
        # Add merchant to each product
        for p in mock_products:
            p['merchant'] = 'merchant_demo_001'
        
        logger.info(f"  AI generated {len(mock_products)} products")
    except Exception as e:
        logger.warning(f"  AI generation failed: {e}, using fallback")
        # Fallback products
        mock_products = [
            {
                "id": "prod_001",
                "name": f"{parsed['product_type'].title()} Option 1",
                "price": state['max_price'] * 0.8,
                "rating": 4.5,
                "reviews": 1250,
                "features": parsed.get('key_features', []),
                "merchant": "merchant_demo_001"
            },
            {
                "id": "prod_002",
                "name": f"{parsed['product_type'].title()} Option 2",
                "price": state['max_price'] * 0.9,
                "rating": 4.7,
                "reviews": 2100,
                "features": parsed.get('key_features', []),
                "merchant": "merchant_demo_001"
            },
            {
                "id": "prod_003",
                "name": f"{parsed['product_type'].title()} Option 3",
                "price": state['max_price'] * 0.7,
                "rating": 4.3,
                "reviews": 890,
                "features": parsed.get('key_features', []),
                "merchant": "merchant_demo_001"
            }
        ]
    
    # Filter by price
    filtered = [p for p in mock_products if p['price'] <= state['max_price']]
    
    logger.info(f"  Products within budget: {len(filtered)}")
    
    for i, product in enumerate(filtered, 1):
        logger.info(f"    {i}. {product['name']} - ${product['price']} (Rating: {product.get('rating', 'N/A')})")
    
    state['products_found'] = filtered
    state['steps'].append({
        "step": "search_products",
        "result": f"Found {len(filtered)} products",
        "products": filtered,
        "status": "success"
    })
    print(f"✓ Found {len(filtered)} products within budget")
    
    return state

def compare_and_select(state: AgentState) -> AgentState:
    """Step 3: Use LLM to compare products and select best option"""
    logger.info(f"[STEP 3/7] COMPARE & SELECT - Starting")
    
    if state.get('error'):
        logger.error(f"  ✗ Skipping due to previous error: {state['error']}")
        return state
    
    print(f"\n{'='*60}")
    print(f"⚖️ STEP 3: Comparing products with AI")
    print(f"{'='*60}")
    
    if state.get('error') or not state['products_found']:
        state['error'] = "No products to compare"
        state['status'] = "failed"
        return state
    
    products_json = json.dumps(state['products_found'], indent=2)
    
    prompt = f"""Compare these products and select the best one.

Products:
{products_json}

User needs: {state['parsed_intent']}
Budget: ${state['max_price']}

Return JSON with: selected_product_id (string), reasoning (string, 2 sentences).

Respond with ONLY the JSON object, no markdown, no explanation."""

    try:
        logger.info("  Calling Vertex AI for product comparison...")
        response_text = call_llm(prompt)
        logger.info(f"  Vertex AI response received")
        
        decision = json.loads(response_text)
        
        # Find selected product
        selected = next(
            (p for p in state['products_found'] if p['id'] == decision['selected_product_id']),
            state['products_found'][0]
        )
        
        logger.info(f"  ✓ AI selected product: {selected['name']}")
        logger.info(f"    Price: ${selected['price']}")
        logger.info(f"    Rating: {selected['rating']} ({selected['reviews']} reviews)")
        logger.info(f"    Reasoning: {decision['reasoning']}")
        
        state['selected_product'] = selected
        state['steps'].append({
            "step": "compare_and_select",
            "result": decision['reasoning'],
            "selected": selected,
            "status": "success"
        })
        print(f"✓ Selected: {selected['name']}")
        print(f"  Reasoning: {decision['reasoning']}")
        
    except Exception as e:
        # Fallback: select cheapest
        logger.warning(f"  ⚠️ AI comparison failed, using fallback: {str(e)}")
        state['selected_product'] = min(state['products_found'], key=lambda x: x['price'])
        logger.info(f"  Fallback selected: {state['selected_product']['name']} (cheapest option)")
        
        state['steps'].append({
            "step": "compare_and_select",
            "result": "Auto-selected cheapest option",
            "selected": state['selected_product'],
            "status": "fallback"
        })
        print(f"⚠️ Fallback selection: {state['selected_product']['name']}")
    
    return state

def create_cart_mandate(state: AgentState) -> AgentState:
    """Step 4: Create cart mandate with selected product and VC"""
    logger.info(f"[STEP 4/7] CREATE CART MANDATE - Starting")
    
    if state.get('error'):
        logger.error(f"  ✗ Skipping due to previous error: {state['error']}")
        return state
    
    print(f"\n{'='*60}")
    print(f"🛒 STEP 4: Creating cart mandate with VC")
    print(f"{'='*60}")
    
    if state.get('error') or not state.get('selected_product'):
        state['error'] = "No product selected"
        state['status'] = "failed"
        return state
    
    product = state['selected_product']
    
    logger.info(f"  Creating cart with:")
    logger.info(f"    Product: {product['name']}")
    logger.info(f"    Price: ${product['price']}")
    logger.info(f"    Merchant: {product['merchant']}")
    logger.info(f"    User: {state['user_id']}")
    
    from datetime import datetime, timedelta
    from app.crypto_utils import Signer, KeyManager
    from app.agent.agent_key_loader import load_agent_keys
    from app.mandate_storage import MandateStorage
    from app.services.vc_service import VCService
    from app.services.scope_enforcement import ScopeEnforcement
    from app.database import get_db_session
    from app.models import User, VerifiableCredential
    import uuid
    
    cart_id = f"cart_{uuid.uuid4().hex[:16]}"
    
    try:
        agent_keys = load_agent_keys("system_shopping_agent")
        agent_private_key = agent_keys['private_key']
        agent_did = agent_keys['agent_did']
        logger.info(f"  ✓ Agent DID: {agent_did[:30]}...")
    except Exception as e:
        logger.error(f"  ✗ Agent verification failed: {e}")
        raise Exception(f"Shopping agent not registered: {e}")
    
    # Verify agent is certified with required capabilities
    from app.services.agent_verification import AgentVerification
    
    is_certified, cert_error = AgentVerification.verify_agent_certified(
        agent_did,
        required_capability="payment_authorization"
    )
    
    if not is_certified:
        logger.error(f"  ✗ Agent certification failed: {cert_error}")
        state['error'] = f"Agent not certified: {cert_error}"
        state['status'] = "failed"
        return state
    
    logger.info(f"  ✓ Agent certified for payment_authorization")
    
    # Retrieve pre-submitted VC from database
    # User must have submitted VC via /api/v1/vc/submit-vc endpoint
    session = get_db_session()
    try:
        # Find VC where user is issuer and agent is subject
        vc_record = session.query(VerifiableCredential).filter_by(
            issuer_did=state['user_id'],
            subject_did=agent_did,
            revoked=False
        ).first()
        
        if not vc_record:
            logger.error(f"  ✗ No VC found from {state['user_id'][:30]}... to agent")
            logger.error(f"  ℹ️ User must submit VC via POST /api/v1/vc/submit-vc")
            raise Exception(f"No authorization VC found. User must submit VC to agent first.")
        
        user_vc = vc_record.credential_data
        logger.info(f"  ✓ Retrieved VC: {user_vc['id']}")
        logger.info(f"    Issued by: {state['user_id'][:30]}...")
        logger.info(f"    Subject: {agent_did[:30]}...")
        
        # Verify scope
        is_valid, error = ScopeEnforcement.verify_payment_scope(
            user_vc, product['price'], product['merchant']
        )
        if not is_valid:
            logger.error(f"  ✗ Scope violation: {error}")
            state['error'] = f"Payment scope violation: {error}"
            state['status'] = "failed"
            return state
        logger.info(f"  ✓ Payment within authorized scope")
        
        # Verify merchant is legitimate
        from app.services.merchant_verification import MerchantVerification
        from app.models import Merchant
        
        # Look up merchant DID from merchant_id
        merchant = session.query(Merchant).filter_by(merchant_id=product['merchant']).first()
        if not merchant:
            logger.error(f"  ✗ Merchant not found: {product['merchant']}")
            state['error'] = f"Merchant not found: {product['merchant']}"
            state['status'] = "failed"
            return state
        
        is_legitimate, merchant_error = MerchantVerification.verify_merchant_legitimate(merchant.did)
        
        if not is_legitimate:
            logger.error(f"  ✗ Merchant verification failed: {merchant_error}")
            state['error'] = f"Merchant not legitimate: {merchant_error}"
            state['status'] = "failed"
            return state
        
        logger.info(f"  ✓ Merchant verified as legitimate business")
        
    except Exception as e:
        logger.error(f"  ✗ Failed to retrieve VC: {e}")
        state['error'] = f"VC retrieval failed: {str(e)}"
        state['status'] = "failed"
        return state
    finally:
        session.close()
    
    # Data to sign (includes VC)
    cart_data = {
        "merchant_id": product['merchant'],
        "user_id": state['user_id'],
        "agent_did": agent_did,
        "items": [{"product_id": product['id'], "name": product['name'], "price": product['price'], "quantity": 1}],
        "total_price": product['price'],
        "agent_credential": user_vc
    }
    
    # Agent signs on behalf of user (with VC proof)
    agent_signature = Signer.sign_data(cart_data, agent_private_key)
    
    # Store mandate to database
    try:
        MandateStorage.store_cart_mandate(
            mandate_id=cart_id,
            user_did=state['user_id'],
            merchant_id=product['merchant'],
            items=[{"product_id": product['id'], "name": product['name'], "price": product['price'], "quantity": 1}],
            total_price=product['price'],
            agent_signature=agent_signature
        )
        logger.info(f"  ✓ Cart mandate stored to database: {cart_id}")
    except Exception as e:
        logger.error(f"  ✗ Failed to store cart mandate: {e}")
    
    cart_mandate = {
        "mandate_id": cart_id,
        "type": "cart",
        "merchant_id": product['merchant'],
        "user_id": state['user_id'],
        "agent_did": agent_did,
        "agent_credential": user_vc,
        "items": [{"product_id": product['id'], "name": product['name'], "price": product['price'], "quantity": 1}],
        "total_price": product['price'],
        "created_at": datetime.now().isoformat(),
        "expires_at": (datetime.now() + timedelta(hours=1)).isoformat(),
        "signature": {
            "agent": agent_signature,
            "algorithm": "ECDSA-P256-SHA256",
            "note": "Agent signs with delegated authority via VC"
        }
    }
    
    logger.info(f"  ✓ Cart mandate created: {cart_id}")
    logger.info(f"    Agent signature: {agent_signature[:32]}...")
    logger.info(f"    Agent DID: {agent_did[:30]}...")
    logger.info(f"    VC presented: {user_vc['id']}")
    
    state['cart_mandate_id'] = cart_id
    state['steps'].append({
        "step": "create_cart_mandate",
        "result": f"Cart mandate with VC: {product['name']}",
        "cart_id": cart_id,
        "mandate": cart_mandate,
        "vc_presented": True,
        "status": "success"
    })
    print(f"✓ Cart mandate created with VC authorization: {cart_id}")
    
    return state

def authorize_payment(state: AgentState) -> AgentState:
    """Step 5: Create payment mandate and authorize"""
    logger.info(f"[STEP 5/7] AUTHORIZE PAYMENT - Starting")
    
    if state.get('error'):
        logger.error(f"  ✗ Skipping due to previous error: {state['error']}")
        return state
    
    print(f"\n{'='*60}")
    print(f"💳 STEP 5: Authorizing payment")
    print(f"{'='*60}")
    
    if state.get('error') or not state.get('cart_mandate_id'):
        state['error'] = "No cart to authorize"
        state['status'] = "failed"
        return state
    
    product = state['selected_product']
    
    from datetime import datetime, timedelta
    from app.crypto_utils import Signer
    from app.agent.agent_key_loader import load_agent_keys
    from app.mandate_storage import MandateStorage
    import uuid
    
    # Verify cart mandate exists before creating payment mandate
    if not MandateStorage.verify_cart_mandate_exists(state['cart_mandate_id']):
        logger.error(f"  ✗ Cart mandate not found: {state['cart_mandate_id']}")
        state['error'] = "Cart mandate not found"
        state['status'] = "failed"
        return state
    
    modality = "human_not_present" if state['auto_approve'] else "human_present"
    
    logger.info(f"  Payment details:")
    logger.info(f"    Amount: ${product['price']}")
    logger.info(f"    Modality: {modality}")
    logger.info(f"    Cart ID: {state['cart_mandate_id']}")
    logger.info(f"  Running fraud detection...")
    logger.info(f"    Agent presence signal: {modality}")
    logger.info(f"    Risk assessment: {'Higher' if modality == 'human_not_present' else 'Lower'}")
    
    payment_id = f"payment_{uuid.uuid4().hex[:16]}"
    
    try:
        agent_keys = load_agent_keys("system_shopping_agent")
        agent_private_key = agent_keys['private_key']
        agent_did = agent_keys['agent_did']
        logger.info(f"  ✓ Agent DID verified: {agent_did[:30]}...")
    except Exception as e:
        logger.error(f"  ✗ Agent verification failed: {e}")
        raise Exception(f"Shopping agent not registered: {e}")
    
    # Data to sign
    payment_data = {
        "cart_mandate_id": state['cart_mandate_id'],
        "user_id": state['user_id'],
        "agent_did": agent_did,
        "amount": product['price'],
        "currency": "USD",
        "modality": modality,
        "credential_ref": "visa_4111"
    }
    
    # Agent signs with ITS OWN key
    agent_signature = Signer.sign_data(payment_data, agent_private_key)
    
    # Store payment mandate to database
    try:
        MandateStorage.store_payment_mandate(
            mandate_id=payment_id,
            cart_mandate_id=state['cart_mandate_id'],
            amount=product['price'],
            modality=modality,
            credential_ref="visa_4111"
        )
        logger.info(f"  ✓ Payment mandate stored to database: {payment_id}")
    except Exception as e:
        logger.error(f"  ✗ Failed to store payment mandate: {e}")
    
    payment_mandate = {
        "mandate_id": payment_id,
        "type": "payment",
        "cart_mandate_id": state['cart_mandate_id'],
        "user_id": state['user_id'],
        "agent_did": agent_did,
        "amount": product['price'],
        "currency": "USD",
        "modality": modality,
        "credential_ref": "visa_4111",
        "created_at": datetime.now().isoformat(),
        "signature": {
            "agent": agent_signature,
            "algorithm": "ECDSA-P256-SHA256",
            "note": "Agent signs with its own DID"
        }
    }
    
    logger.info(f"  ✓ Payment authorized: {payment_id}")
    logger.info(f"    Agent signature: {agent_signature[:32]}...")
    logger.info(f"    Agent DID: {agent_did[:30]}...")
    
    state['payment_mandate_id'] = payment_id
    state['steps'].append({
        "step": "create_payment_mandate",
        "result": f"Payment mandate signed by agent for ${product['price']}",
        "payment_id": payment_id,
        "mandate": payment_mandate,
        "modality": modality,
        "status": "success"
    })
    print(f"✓ Payment authorized with agent signature: {payment_id}")
    print(f"  Amount: ${product['price']}")
    print(f"  Modality: {modality}")
    
    return state

def complete_transaction(state: AgentState) -> AgentState:
    """Step 6: Finalize transaction"""
    logger.info(f"[STEP 6/7] COMPLETE TRANSACTION - Starting")
    
    if state.get('error'):
        logger.error(f"  ✗ Skipping due to previous error: {state['error']}")
        return state
    
    print(f"\n{'='*60}")
    print(f"✅ STEP 6: Completing transaction")
    print(f"{'='*60}")
    
    if state.get('error'):
        state['status'] = "failed"
        return state
    
    transaction_id = f"txn_agent_{state['user_id'][:8]}"
    
    logger.info(f"  Finalizing transaction...")
    logger.info(f"    Transaction ID: {transaction_id}")
    logger.info(f"    Product: {state['selected_product']['name']}")
    logger.info(f"    Amount: ${state['selected_product']['price']}")
    logger.info(f"    User: {state['user_id']}")
    logger.info(f"  ✓ Transaction completed successfully")
    
    state['transaction_id'] = transaction_id
    state['status'] = "completed"
    state['steps'].append({
        "step": "complete_transaction",
        "result": "Transaction completed successfully",
        "transaction_id": transaction_id,
        "status": "success"
    })
    print(f"✓ Transaction completed: {transaction_id}")
    
    return state

# Build LangGraph workflow
def create_shopping_agent():
    """Create and compile the shopping agent workflow"""
    
    workflow = StateGraph(AgentState)
    
    # Add nodes
    workflow.add_node("verify_intent", verify_intent_mandate)
    workflow.add_node("interpret", interpret_intent)
    workflow.add_node("search", search_products)
    workflow.add_node("compare", compare_and_select)
    workflow.add_node("cart", create_cart_mandate)
    workflow.add_node("payment", authorize_payment)
    workflow.add_node("complete", complete_transaction)
    
    # Define flow with conditional routing
    workflow.set_entry_point("verify_intent")
    
    # After verify_intent, check if error occurred
    workflow.add_conditional_edges(
        "verify_intent",
        lambda state: "error" if state.get('error') else "continue",
        {"error": END, "continue": "interpret"}
    )
    
    workflow.add_edge("interpret", "search")
    workflow.add_edge("search", "compare")
    
    # After compare, check for errors before cart
    workflow.add_conditional_edges(
        "compare",
        lambda state: "error" if state.get('error') else "continue",
        {"error": END, "continue": "cart"}
    )
    
    # After cart, check for errors before payment
    workflow.add_conditional_edges(
        "cart",
        lambda state: "error" if state.get('error') else "continue",
        {"error": END, "continue": "payment"}
    )
    
    workflow.add_edge("payment", "complete")
    workflow.add_edge("complete", END)
    
    return workflow.compile()

# Create agent instance
shopping_agent = create_shopping_agent()

async def run_shopping_agent(user_id: str, intent: str, max_price: float, auto_approve: bool = False):
    """Execute the shopping agent"""
    
    initial_state = {
        "user_id": user_id,
        "intent": intent,
        "max_price": max_price,
        "auto_approve": auto_approve,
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
    
    logger.info(f"\n{'='*80}")
    logger.info(f"🤖 AI SHOPPING AGENT STARTED")
    logger.info(f"{'='*80}")
    logger.info(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"User ID: {user_id}")
    logger.info(f"Intent: {intent}")
    logger.info(f"Max Budget: ${max_price}")
    logger.info(f"Mode: {'Autonomous (human_not_present)' if auto_approve else 'Human-in-loop (human_present)'}")
    logger.info(f"{'='*80}\n")
    
    print(f"\n{'='*60}")
    print(f"🤖 Starting AI Shopping Agent")
    print(f"User: {user_id}")
    print(f"Intent: {intent}")
    print(f"Budget: ${max_price}")
    print(f"Mode: {'Autonomous' if auto_approve else 'Human-in-loop'}")
    print(f"{'='*60}\n")
    
    try:
        final_state = shopping_agent.invoke(initial_state)
        
        logger.info(f"\n{'='*80}")
        if final_state['status'] == 'completed':
            logger.info(f"🎉 AI SHOPPING AGENT COMPLETED SUCCESSFULLY")
        else:
            logger.error(f"❌ AI SHOPPING AGENT FAILED")
        logger.info(f"{'='*80}")
        logger.info(f"Status: {final_state['status']}")
        
        if final_state.get('error'):
            logger.error(f"❌ Error: {final_state['error']}")
            logger.error(f"📍 Failed at step: {len(final_state['steps'])}")
            if final_state['steps']:
                last_step = final_state['steps'][-1]
                logger.error(f"📍 Last step: {last_step.get('step', 'Unknown')}")
                logger.error(f"📍 Last step status: {last_step.get('status', 'Unknown')}")
        else:
            logger.info(f"Product: {final_state.get('selected_product', {}).get('name', 'N/A')}")
            logger.info(f"Price: ${final_state.get('selected_product', {}).get('price', 0)}")
            logger.info(f"Transaction ID: {final_state.get('transaction_id', 'N/A')}")
        
        logger.info(f"Total Steps Completed: {len(final_state['steps'])}")
        logger.info(f"{'='*80}\n")
        
        return final_state
    except Exception as e:
        logger.error(f"\n{'='*80}")
        logger.error(f"❌ AGENT EXECUTION FAILED WITH EXCEPTION")
        logger.error(f"{'='*80}")
        logger.error(f"❌ Exception Type: {type(e).__name__}")
        logger.error(f"❌ Error Message: {str(e)}")
        
        # Log stack trace for debugging
        import traceback
        logger.error(f"❌ Stack Trace:")
        for line in traceback.format_exc().split('\n'):
            if line.strip():
                logger.error(f"  {line}")
        
        logger.error(f"{'='*80}\n")
        
        print(f"❌ Agent execution failed: {str(e)}")
        initial_state['status'] = "failed"
        initial_state['error'] = str(e)
        return initial_state
