"""Mandate Storage Service - Store and retrieve mandates"""
from app.database import SessionLocal
from app.models import IntentMandate, CartMandate, PaymentMandate
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class MandateStorage:
    """Simple mandate storage without complex validation"""
    
    @staticmethod
    def store_cart_mandate(mandate_id: str, user_did: str, merchant_id: str, 
                          items: list, total_price: float, agent_signature: str,
                          intent_mandate_id: str = None):
        """Store cart mandate to database"""
        from app.audit_logger import AuditLogger
        
        db = SessionLocal()
        try:
            db_mandate = CartMandate(
                id=mandate_id,
                intent_mandate_id=intent_mandate_id,
                merchant_id=merchant_id,
                user_id=user_did,
                items=items,
                total_price=total_price,
                merchant_signature=agent_signature,
                user_signature=agent_signature,  # Agent signs on behalf
                created_at=datetime.utcnow(),
                is_valid=True
            )
            db.add(db_mandate)
            db.commit()
            logger.info(f"[MANDATE STORAGE] ✓ Stored cart mandate: {mandate_id}")
            
            # Audit log
            AuditLogger.log(
                action="cart_mandate_created",
                entity_type="mandate",
                entity_id=mandate_id,
                actor=user_did,
                details={"merchant_id": merchant_id, "total_price": total_price}
            )
            
            return mandate_id
        except Exception as e:
            db.rollback()
            logger.error(f"[MANDATE STORAGE] ✗ Failed to store cart mandate: {e}")
            raise
        finally:
            db.close()
    
    @staticmethod
    def store_payment_mandate(mandate_id: str, cart_mandate_id: str, 
                             amount: float, modality: str, credential_ref: str):
        """Store payment mandate to database"""
        from app.audit_logger import AuditLogger
        
        db = SessionLocal()
        try:
            db_mandate = PaymentMandate(
                id=mandate_id,
                cart_mandate_id=cart_mandate_id,
                modality=modality,
                amount=amount,
                credential_ref=credential_ref,
                created_at=datetime.utcnow(),
                is_valid=True
            )
            db.add(db_mandate)
            db.commit()
            logger.info(f"[MANDATE STORAGE] ✓ Stored payment mandate: {mandate_id}")
            
            # Audit log
            AuditLogger.log(
                action="payment_mandate_created",
                entity_type="mandate",
                entity_id=mandate_id,
                details={"cart_mandate_id": cart_mandate_id, "amount": amount, "modality": modality}
            )
            
            return mandate_id
        except Exception as e:
            db.rollback()
            logger.error(f"[MANDATE STORAGE] ✗ Failed to store payment mandate: {e}")
            raise
        finally:
            db.close()
    
    @staticmethod
    def get_cart_mandate(mandate_id: str):
        """Retrieve cart mandate from database"""
        db = SessionLocal()
        try:
            mandate = db.query(CartMandate).filter_by(id=mandate_id).first()
            if mandate:
                logger.info(f"[MANDATE STORAGE] ✓ Retrieved cart mandate: {mandate_id}")
            else:
                logger.warning(f"[MANDATE STORAGE] ✗ Cart mandate not found: {mandate_id}")
            return mandate
        finally:
            db.close()
    
    @staticmethod
    def get_payment_mandate(mandate_id: str):
        """Retrieve payment mandate from database"""
        db = SessionLocal()
        try:
            mandate = db.query(PaymentMandate).filter_by(id=mandate_id).first()
            if mandate:
                logger.info(f"[MANDATE STORAGE] ✓ Retrieved payment mandate: {mandate_id}")
            else:
                logger.warning(f"[MANDATE STORAGE] ✗ Payment mandate not found: {mandate_id}")
            return mandate
        finally:
            db.close()
    
    @staticmethod
    def verify_cart_mandate_exists(mandate_id: str) -> bool:
        """Verify cart mandate exists and is valid"""
        mandate = MandateStorage.get_cart_mandate(mandate_id)
        if not mandate:
            logger.error(f"[MANDATE VERIFY] ✗ Cart mandate not found: {mandate_id}")
            return False
        if not mandate.is_valid:
            logger.error(f"[MANDATE VERIFY] ✗ Cart mandate invalid: {mandate_id}")
            return False
        logger.info(f"[MANDATE VERIFY] ✓ Cart mandate valid: {mandate_id}")
        return True
    
    @staticmethod
    def verify_payment_mandate_exists(mandate_id: str) -> bool:
        """Verify payment mandate exists and is valid"""
        mandate = MandateStorage.get_payment_mandate(mandate_id)
        if not mandate:
            logger.error(f"[MANDATE VERIFY] ✗ Payment mandate not found: {mandate_id}")
            return False
        if not mandate.is_valid:
            logger.error(f"[MANDATE VERIFY] ✗ Payment mandate invalid: {mandate_id}")
            return False
        logger.info(f"[MANDATE VERIFY] ✓ Payment mandate valid: {mandate_id}")
        return True
