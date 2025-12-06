"""Audit Log Query Endpoints"""
from fastapi import APIRouter, Query
from typing import Optional
from app.audit_logger import AuditLogger

router = APIRouter()

@router.get("/logs")
async def get_audit_logs(
    entity_type: Optional[str] = Query(None, description="Filter by entity type (user, mandate, transaction)"),
    entity_id: Optional[str] = Query(None, description="Filter by entity ID"),
    action: Optional[str] = Query(None, description="Filter by action"),
    limit: int = Query(100, description="Max number of logs to return")
):
    """Query audit logs with filters"""
    logs = AuditLogger.get_logs(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        limit=limit
    )
    
    return {
        "count": len(logs),
        "logs": logs
    }

@router.get("/logs/entity/{entity_id:path}")
async def get_entity_audit_trail(entity_id: str, limit: int = Query(100)):
    """Get complete audit trail for a specific entity"""
    logs = AuditLogger.get_logs(entity_id=entity_id, limit=limit)
    
    return {
        "entity_id": entity_id,
        "count": len(logs),
        "audit_trail": logs
    }

@router.get("/logs/actions")
async def get_available_actions():
    """Get list of all logged actions"""
    return {
        "actions": [
            "user_registered",
            "cart_mandate_created",
            "payment_mandate_created",
            "fraud_check_completed",
            "payment_authorized",
            "payment_declined"
        ]
    }
