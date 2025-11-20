from fastapi import APIRouter
import uuid

router = APIRouter()

@router.get("/test")
async def test_route():
    print("🔍 Backend: Test route hit!")
    return {"message": "Mandates router working"}

@router.post("/intent")
async def ingest_intent_mandate(req: dict):
    """Minimal test version"""
    
    print(f"🔍 Backend: Received request: {req}")
    
    mandate_id = f"intent_{uuid.uuid4()}"
    print(f"🔍 Backend: Generated mandate_id: {mandate_id}")
    
    return {"mandate_id": mandate_id, "status": "verified"}