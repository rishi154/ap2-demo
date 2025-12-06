"""Structured Audit Logging Service"""
from app.database import SessionLocal
from app.models import AuditLog
from datetime import datetime
import uuid
import logging

logger = logging.getLogger(__name__)

class AuditLogger:
    """Simple structured audit logger"""
    
    @staticmethod
    def log(action: str, entity_type: str, entity_id: str, actor: str = None, details: dict = None):
        """
        Log an audit event to database
        
        Args:
            action: Action performed (e.g., "user_registered", "mandate_created", "payment_authorized")
            entity_type: Type of entity (e.g., "user", "mandate", "transaction")
            entity_id: ID of the entity
            actor: DID of actor performing action (optional)
            details: Additional details as dict (optional)
        """
        db = SessionLocal()
        try:
            audit_id = str(uuid.uuid4())
            
            audit_entry = AuditLog(
                id=audit_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                details={
                    "actor": actor,
                    **(details or {})
                },
                created_at=datetime.utcnow()
            )
            
            db.add(audit_entry)
            db.commit()
            
            logger.info(f"[AUDIT] {action} | {entity_type}:{entity_id} | actor:{actor}")
            return audit_id
            
        except Exception as e:
            db.rollback()
            logger.error(f"[AUDIT] Failed to log: {e}")
            # Don't fail the operation if audit logging fails
            return None
        finally:
            db.close()
    
    @staticmethod
    def get_logs(entity_type: str = None, entity_id: str = None, action: str = None, limit: int = 100):
        """Query audit logs"""
        db = SessionLocal()
        try:
            query = db.query(AuditLog)
            
            if entity_type:
                query = query.filter_by(entity_type=entity_type)
            if entity_id:
                query = query.filter_by(entity_id=entity_id)
            if action:
                query = query.filter_by(action=action)
            
            logs = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
            
            return [
                {
                    "id": log.id,
                    "action": log.action,
                    "entity_type": log.entity_type,
                    "entity_id": log.entity_id,
                    "details": log.details,
                    "created_at": log.created_at.isoformat()
                }
                for log in logs
            ]
        finally:
            db.close()
