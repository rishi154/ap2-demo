"""Mandate Service - Intent, Cart, and Payment Mandates"""
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import uuid


class MandateService:
    """Manages AP2 mandate lifecycle"""
    
    @staticmethod
    def create_intent_mandate(
        user_did: str,
        intent_text: str,
        conditions: Optional[Dict[str, Any]] = None,
        expires_in_hours: int = 24
    ) -> Dict[str, Any]:
        """
        Create an intent mandate
        
        Args:
            user_did: User's DID
            intent_text: Natural language intent
            conditions: Optional conditions
            expires_in_hours: Expiration time
            
        Returns:
            Intent mandate dictionary
        """
        mandate_id = f"intent_{uuid.uuid4().hex[:12]}"
        created_at = datetime.utcnow()
        expires_at = created_at + timedelta(hours=expires_in_hours)
        
        return {
            "mandate_id": mandate_id,
            "type": "intent",
            "user_did": user_did,
            "intent_text": intent_text,
            "conditions": conditions or {},
            "created_at": created_at.isoformat() + "Z",
            "expires_at": expires_at.isoformat() + "Z",
            "status": "active"
        }
    
    @staticmethod
    def create_cart_mandate(
        buyer_did: str,
        seller_did: str,
        items: list,
        total_price: float,
        intent_mandate_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a cart mandate
        
        Args:
            buyer_did: Buyer's DID
            seller_did: Seller's DID
            items: List of items
            total_price: Total price
            intent_mandate_id: Optional reference to intent
            
        Returns:
            Cart mandate dictionary (unsigned)
        """
        mandate_id = f"cart_{uuid.uuid4().hex[:12]}"
        created_at = datetime.utcnow()
        
        return {
            "mandate_id": mandate_id,
            "type": "cart",
            "intent_mandate_id": intent_mandate_id,
            "buyer_did": buyer_did,
            "seller_did": seller_did,
            "items": items,
            "total_price": total_price,
            "created_at": created_at.isoformat() + "Z",
            "status": "pending_signatures"
        }
    
    @staticmethod
    def create_payment_mandate(
        cart_mandate_id: str,
        amount: float,
        modality: str = "autonomous",
        credential_ref: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a payment mandate
        
        Args:
            cart_mandate_id: Reference to cart mandate
            amount: Payment amount
            modality: Payment modality (human_present, autonomous)
            credential_ref: Reference to authorization credential
            
        Returns:
            Payment mandate dictionary (unsigned)
        """
        mandate_id = f"payment_{uuid.uuid4().hex[:12]}"
        created_at = datetime.utcnow()
        
        return {
            "mandate_id": mandate_id,
            "type": "payment",
            "cart_mandate_id": cart_mandate_id,
            "amount": amount,
            "modality": modality,
            "credential_ref": credential_ref,
            "created_at": created_at.isoformat() + "Z",
            "status": "pending_authorization"
        }
    
    @staticmethod
    def validate_mandate_chain(
        intent_mandate: Optional[Dict],
        cart_mandate: Dict,
        payment_mandate: Dict
    ) -> tuple[bool, Optional[str]]:
        """
        Validate mandate chain integrity
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check cart references intent (if provided)
        if intent_mandate:
            if cart_mandate.get("intent_mandate_id") != intent_mandate.get("mandate_id"):
                return False, "Cart mandate does not reference intent"
        
        # Check payment references cart
        if payment_mandate.get("cart_mandate_id") != cart_mandate.get("mandate_id"):
            return False, "Payment mandate does not reference cart"
        
        # Check amounts match
        if payment_mandate.get("amount") != cart_mandate.get("total_price"):
            return False, "Payment amount does not match cart total"
        
        return True, None
