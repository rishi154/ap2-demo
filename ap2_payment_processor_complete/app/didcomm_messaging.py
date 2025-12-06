"""DIDComm v2 Messaging Implementation"""
import json
import uuid
import time
import base64
from typing import Dict, Any, List
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
import logging

logger = logging.getLogger(__name__)

# DIDComm message type URIs
class MessageTypes:
    """Standard DIDComm message type URIs"""
    PAYMENT_REQUEST = "https://didcomm.org/ap2/1.0/payment-request"
    CART_CREATE = "https://didcomm.org/ap2/1.0/cart-create"
    CART_RESPONSE = "https://didcomm.org/ap2/1.0/cart-response"
    FRAUD_CHECK = "https://didcomm.org/ap2/1.0/fraud-check"
    FRAUD_RESULT = "https://didcomm.org/ap2/1.0/fraud-result"
    PAYMENT_AUTHORIZE = "https://didcomm.org/ap2/1.0/payment-authorize"
    PAYMENT_RESULT = "https://didcomm.org/ap2/1.0/payment-result"

def base64url_encode(data: bytes) -> str:
    """Base64URL encode without padding"""
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('utf-8')

def base64url_decode(data: str) -> bytes:
    """Base64URL decode with padding"""
    padding = 4 - (len(data) % 4)
    if padding != 4:
        data += '=' * padding
    return base64.urlsafe_b64decode(data)

class JWSigner:
    """JWS (JSON Web Signature) implementation for DIDComm"""
    
    @staticmethod
    def create_jws(payload: Dict, private_key, kid: str) -> str:
        """
        Create JWS signature in compact serialization format
        
        Args:
            payload: Message payload to sign
            private_key: ECDSA private key
            kid: Key ID (verification method URI)
            
        Returns:
            JWS compact serialization: header.payload.signature
        """
        # JWS Header
        header = {
            "alg": "ES256",  # ECDSA with SHA-256
            "typ": "application/didcomm-signed+json",
            "kid": kid
        }
        
        # Encode header and payload
        header_b64 = base64url_encode(json.dumps(header, separators=(',', ':')).encode())
        payload_b64 = base64url_encode(json.dumps(payload, separators=(',', ':')).encode())
        
        # Create signing input
        signing_input = f"{header_b64}.{payload_b64}".encode()
        
        # Sign with ECDSA
        signature = private_key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
        signature_b64 = base64url_encode(signature)
        
        # Return compact JWS
        return f"{header_b64}.{payload_b64}.{signature_b64}"
    
    @staticmethod
    def verify_jws(jws: str, public_key) -> Dict:
        """
        Verify JWS signature and return payload
        
        Args:
            jws: JWS compact serialization
            public_key: ECDSA public key
            
        Returns:
            Verified payload as dict
        """
        try:
            parts = jws.split('.')
            if len(parts) != 3:
                raise ValueError("Invalid JWS format")
            
            header_b64, payload_b64, signature_b64 = parts
            
            # Verify signature
            signing_input = f"{header_b64}.{payload_b64}".encode()
            signature = base64url_decode(signature_b64)
            
            public_key.verify(signature, signing_input, ec.ECDSA(hashes.SHA256()))
            
            # Decode payload
            payload_json = base64url_decode(payload_b64).decode()
            return json.loads(payload_json)
            
        except Exception as e:
            logger.error(f"[JWS] Verification failed: {e}")
            raise ValueError(f"JWS verification failed: {str(e)}")

class DIDCommMessage:
    """DIDComm v2 Message"""
    
    def __init__(self, 
                 type_uri: str,
                 from_did: str,
                 to: List[str],
                 body: Dict[str, Any],
                 id: str = None,
                 thid: str = None,
                 created_time: int = None):
        """
        Create DIDComm message
        
        Args:
            type_uri: Message type URI (e.g., https://didcomm.org/ap2/1.0/payment-request)
            from_did: Sender DID
            to: List of recipient DIDs
            body: Message body
            id: Message ID (generated if not provided)
            thid: Thread ID for conversation threading
            created_time: Unix timestamp (current time if not provided)
        """
        self.id = id or str(uuid.uuid4())
        self.type = type_uri
        self.from_did = from_did
        self.to = to if isinstance(to, list) else [to]
        self.created_time = created_time or int(time.time())
        self.body = body
        self.thid = thid
    
    def to_dict(self) -> Dict:
        """Convert to DIDComm message dict"""
        message = {
            "@context": [
                "https://www.w3.org/ns/did/v1",
                "https://didcomm.org/messaging/contexts/v2"
            ],
            "id": self.id,
            "type": self.type,
            "from": self.from_did,
            "to": self.to,
            "created_time": self.created_time,
            "body": self.body
        }
        
        if self.thid:
            message["thid"] = self.thid
        
        return message

class DIDCommMessaging:
    """DIDComm Messaging Service"""
    
    @staticmethod
    def create_signed_message(
        type_uri: str,
        from_did: str,
        to: List[str],
        body: Dict[str, Any],
        private_key,
        verification_method: str = None,
        thid: str = None
    ) -> Dict:
        """
        Create signed DIDComm message with JWS
        
        Args:
            type_uri: Message type URI
            from_did: Sender DID
            to: Recipient DID(s)
            body: Message body
            private_key: Sender's private key
            verification_method: Key ID (defaults to from_did#key-1)
            thid: Thread ID for conversation
            
        Returns:
            Signed DIDComm message with JWS
        """
        # Create message
        message = DIDCommMessage(type_uri, from_did, to, body, thid=thid)
        payload = message.to_dict()
        
        # Create JWS signature
        kid = verification_method or f"{from_did}#key-1"
        jws = JWSigner.create_jws(payload, private_key, kid)
        
        # Return signed message
        signed_message = {
            "@context": payload["@context"],
            "id": payload["id"],
            "type": payload["type"],
            "from": payload["from"],
            "to": payload["to"],
            "created_time": payload["created_time"],
            "body": payload["body"]
        }
        
        if thid:
            signed_message["thid"] = thid
        
        # Add JWS signature
        signed_message["signature"] = {
            "type": "JsonWebSignature2020",
            "jws": jws
        }
        
        logger.info(f"[DIDComm] Created signed message: {type_uri} from {from_did[:20]}...")
        return signed_message
    
    @staticmethod
    def verify_signed_message(message: Dict, public_key) -> bool:
        """
        Verify DIDComm message signature
        
        Args:
            message: Signed DIDComm message
            public_key: Sender's public key
            
        Returns:
            True if signature valid
        """
        try:
            if "signature" not in message:
                raise ValueError("Message not signed")
            
            jws = message["signature"]["jws"]
            
            # Verify JWS
            payload = JWSigner.verify_jws(jws, public_key)
            
            # Verify payload matches message
            if payload["id"] != message["id"]:
                raise ValueError("Message ID mismatch")
            if payload["type"] != message["type"]:
                raise ValueError("Message type mismatch")
            
            logger.info(f"[DIDComm] ✓ Signature verified for message {message['id']}")
            return True
            
        except Exception as e:
            logger.error(f"[DIDComm] ✗ Verification failed: {e}")
            return False
    
    @staticmethod
    def create_response(
        original_message: Dict,
        response_type: str,
        from_did: str,
        body: Dict[str, Any],
        private_key
    ) -> Dict:
        """
        Create response to a DIDComm message (maintains thread)
        
        Args:
            original_message: Original message to respond to
            response_type: Response message type URI
            from_did: Responder DID
            body: Response body
            private_key: Responder's private key
            
        Returns:
            Signed response message with thread ID
        """
        # Use original message ID as thread ID
        thid = original_message.get("thid") or original_message["id"]
        
        # Response goes back to original sender
        to = [original_message["from"]]
        
        return DIDCommMessaging.create_signed_message(
            type_uri=response_type,
            from_did=from_did,
            to=to,
            body=body,
            private_key=private_key,
            thid=thid
        )

# Convenience functions for common message types
def create_payment_request(from_did: str, to_did: str, amount: float, 
                          currency: str, private_key) -> Dict:
    """Create payment request message"""
    return DIDCommMessaging.create_signed_message(
        type_uri=MessageTypes.PAYMENT_REQUEST,
        from_did=from_did,
        to=[to_did],
        body={
            "amount": amount,
            "currency": currency,
            "timestamp": int(time.time())
        },
        private_key=private_key
    )

def create_cart_message(from_did: str, to_did: str, cart_data: Dict, 
                       private_key) -> Dict:
    """Create cart creation message"""
    return DIDCommMessaging.create_signed_message(
        type_uri=MessageTypes.CART_CREATE,
        from_did=from_did,
        to=[to_did],
        body=cart_data,
        private_key=private_key
    )

def create_fraud_check(from_did: str, to_did: str, transaction_data: Dict,
                      private_key) -> Dict:
    """Create fraud check message"""
    return DIDCommMessaging.create_signed_message(
        type_uri=MessageTypes.FRAUD_CHECK,
        from_did=from_did,
        to=[to_did],
        body=transaction_data,
        private_key=private_key
    )
