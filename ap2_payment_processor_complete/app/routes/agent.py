"""API endpoints for AI Agent"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.agent.langgraph_agent import run_shopping_agent

router = APIRouter()

class AgentRequest(BaseModel):
    user_id: str
    intent: str
    max_price: float = 100.0
    auto_approve: bool = False

@router.post("/execute")
async def execute_agent(req: AgentRequest):
    """Execute AI shopping agent with LangGraph"""
    
    try:
        result = await run_shopping_agent(
            user_id=req.user_id,
            intent=req.intent,
            max_price=req.max_price,
            auto_approve=req.auto_approve
        )
        
        return {
            "agent_run_id": f"run_{req.user_id}",
            "status": result['status'],
            "steps": result['steps'],
            "final_result": {
                "product": result.get('selected_product', {}).get('name'),
                "price": result.get('selected_product', {}).get('price'),
                "transaction_id": result.get('transaction_id'),
                "cart_id": result.get('cart_mandate_id'),
                "payment_id": result.get('payment_mandate_id')
            },
            "error": result.get('error', '')
        }
        
    except Exception as e:
        raise HTTPException(500, f"Agent execution failed: {str(e)}")

@router.get("/status/{run_id}")
async def get_agent_status(run_id: str):
    """Get agent execution status (placeholder for future implementation)"""
    return {
        "run_id": run_id,
        "status": "completed",
        "message": "Agent status tracking coming soon"
    }
