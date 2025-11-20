"""Merchant Agent - Manages inventory, pricing, and cart operations"""
from typing import TypedDict, List
from langgraph.graph import StateGraph, END
import json
import os
import logging
from datetime import datetime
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

class MerchantState(TypedDict):
    merchant_id: str
    action: str  # 'price_check', 'inventory_check', 'create_cart'
    product_ids: List[str]
    user_id: str
    product_price: float
    
    # Results
    pricing: dict
    inventory: dict
    cart_data: dict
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

def check_pricing(state: MerchantState) -> MerchantState:
    """Check and optimize pricing for products"""
    logger.info(f"[MERCHANT] Checking pricing for {len(state['product_ids'])} products")
    
    prompt = f"""Analyze pricing strategy for these products: {state['product_ids']}

Consider: market rates, competitor pricing, demand.
Return JSON with: {{product_id: {{base_price: float, suggested_price: float, discount: float}}}}

Respond with ONLY the JSON object."""
    
    try:
        response = call_llm(prompt)
        pricing = json.loads(response)
        state['pricing'] = pricing
        state['steps'].append({"step": "check_pricing", "result": "Pricing analyzed", "status": "success"})
        logger.info(f"[MERCHANT] Pricing checked: {len(pricing)} products")
    except Exception as e:
        logger.error(f"[MERCHANT] Pricing check failed: {e}")
        state['pricing'] = {pid: {"base_price": 89.99, "suggested_price": 89.99, "discount": 0} for pid in state['product_ids']}
        state['steps'].append({"step": "check_pricing", "result": "Used default pricing", "status": "fallback"})
    
    return state

def check_inventory(state: MerchantState) -> MerchantState:
    """Verify inventory availability"""
    logger.info(f"[MERCHANT] Checking inventory")
    
    # Mock inventory check
    inventory = {pid: {"available": True, "quantity": 50, "warehouse": "US-EAST-1"} for pid in state['product_ids']}
    
    state['inventory'] = inventory
    state['steps'].append({"step": "check_inventory", "result": f"{len(inventory)} items in stock", "status": "success"})
    logger.info(f"[MERCHANT] Inventory verified")
    
    return state

def create_cart(state: MerchantState) -> MerchantState:
    """Create cart with verified pricing and inventory"""
    logger.info(f"[MERCHANT] Creating cart for user {state['user_id']}")
    
    items = []
    total = 0
    for pid in state['product_ids']:
        # Use actual product price from shopping agent
        price = state.get('product_price') or state['pricing'].get(pid, {}).get('base_price', 89.99)
        items.append({"product_id": pid, "price": price, "quantity": 1})
        total += price
    
    cart_data = {
        "merchant_id": state['merchant_id'],
        "user_id": state['user_id'],
        "items": items,
        "total_price": total,
        "created_at": datetime.now().isoformat()
    }
    
    state['cart_data'] = cart_data
    state['status'] = "completed"
    state['steps'].append({"step": "create_cart", "result": f"Cart created: ${total}", "status": "success"})
    logger.info(f"[MERCHANT] Cart created: ${total}")
    
    return state

def create_merchant_agent():
    workflow = StateGraph(MerchantState)
    
    workflow.add_node("pricing", check_pricing)
    workflow.add_node("inventory", check_inventory)
    workflow.add_node("cart", create_cart)
    
    workflow.set_entry_point("pricing")
    workflow.add_edge("pricing", "inventory")
    workflow.add_edge("inventory", "cart")
    workflow.add_edge("cart", END)
    
    return workflow.compile()

merchant_agent = create_merchant_agent()

async def run_merchant_agent(merchant_id: str, product_ids: List[str], user_id: str, product_price: float = None):
    initial_state = {
        "merchant_id": merchant_id,
        "action": "create_cart",
        "product_ids": product_ids,
        "user_id": user_id,
        "product_price": product_price,
        "pricing": {},
        "inventory": {},
        "cart_data": {},
        "status": "running",
        "steps": []
    }
    
    logger.info(f"[MERCHANT AGENT] Starting for merchant {merchant_id}")
    final_state = merchant_agent.invoke(initial_state)
    logger.info(f"[MERCHANT AGENT] Completed: {final_state['status']}")
    
    return final_state
