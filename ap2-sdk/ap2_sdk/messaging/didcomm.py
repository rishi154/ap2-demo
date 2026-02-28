"""DIDComm v2 Messaging Implementation"""
import json
import uuid
import time
import base64
from typing import Dict, Any, List, Optional
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec


class MessageTypes:
    """Standard DIDComm message type URIs"""
    PAYMENT_REQUEST = "https://didcomm.org/ap2/1.0/payment-request"
    CART_CREATE = "https://didcomm.org/ap2/1.0/cart-create"
    CART_RESPONSE = "https://didcomm.org/ap2/1.0/cart-response"
    FRAUD_CHECK = "https://didcomm.org/ap2/1.0/fraud-check"
    FRAUD_RESULT = "https://didcomm.org/ap2/1.0/fraud-result"
    PAYMENT_AUTHORIZE = "https://didcomm.org/ap2/1.0/payment-authorize"
    PAYMENT_RESULT = "https://didcomm.org/ap2/1.0/payment-result"
    
    # Procurement-specific (for SME use case)
    PROCUREMENT_RFQ = "https://didcomm.org/procurement/1.0/rfq-request"
    PROCUREMENT_QUOTE = "https://didcomm.org/procurement/1.0/rfq-response"
    PROCUREMENT_NEGOTIATE = "https://didcomm.org/procurement/1.0/negotiate"
    PROCUREMENT_PO = "https://didcomm.org/procurement/1.0/purchase-order"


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
    """JWS (JSON Web Signature) for DIDComm"""
    
    @staticmethod
    def create_jws(payload: Dict, private_key, kid: str) -> str:
        """
        Create JWS signature
        
        Args:
            payload: Message payload
            private_key: ECDSA private key
            kid: Key ID
            
        Returns:
            JWS compact serialization
        """
        header = {
            "alg": "ES256",
            "typ": "application/didcomm-signed+json",
            "kid": kid
        }
        
        header_b64 = base64url_encode(json.dumps(header, separators=(',', ':')).encode())
        payload_b64 = base64url_encode(json.dumps(payload, separators=(',', ':')).encode())
        
        signing_input = f"{header_b64}.{payload_b64}".encode()
        signature = private_key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
        signature_b64 = base64url_encode(signature)
        
        return f"{header_b64}.{payload_b64}.{signature_b64}"
    
    @staticmethod
    def verify_jws(jws: str, public_key) -> Dict:
        """Verify JWS and return payload"""
        parts = jws.split('.')
        if len(parts) != 3:
            raise ValueError("Invalid JWS format")
        
        header_b64, payload_b64, signature_b64 = parts
        
        signing_input = f"{header_b64}.{payload_b64}".encode()
        signature = base64url_decode(signature_b64)
        
        public_key.verify(signature, signing_input, ec.ECDSA(hashes.SHA256()))
        
        payload_json = base64url_decode(payload_b64).decode()
        return json.loads(payload_json)


class DIDCommMessaging:
    """DIDComm v2 Messaging Service"""
    
    @staticmethod
    def create_signed_message(
        type_uri: str,
        from_did: str,
        to: List[str],
        body: Dict[str, Any],
        private_key,
        verification_method: Optional[str] = None,
        thid: Optional[str] = None
    ) -> Dict:
        """
        Create signed DIDComm message
        
        Args:
            type_uri: Message type URI
            from_did: Sender DID
            to: Recipient DID(s)
            body: Message body
            private_key: Sender's private key
            verification_method: Key ID
            thid: Thread ID
            
        Returns:
            Signed DIDComm message
        """
        message_id = str(uuid.uuid4())
        created_time = int(time.time())
        
        payload = {
            "@context": [
                "https://www.w3.org/ns/did/v1",
                "https://didcomm.org/messaging/contexts/v2"
            ],
            "id": message_id,
            "type": type_uri,
            "from": from_did,
            "to": to if isinstance(to, list) else [to],
            "created_time": created_time,
            "body": body
        }
        
        if thid:
            payload["thid"] = thid
        
        kid = verification_method or f"{from_did}#key-1"
        jws = JWSigner.create_jws(payload, private_key, kid)
        
        signed_message = payload.copy()
        signed_message["signature"] = {
            "type": "JsonWebSignature2020",
            "jws": jws
        }
        
        return signed_message
    
    @staticmethod
    def verify_signed_message(message: Dict, public_key) -> bool:
        """Verify DIDComm message signature"""
        try:
            if "signature" not in message:
                return False
            
            jws = message["signature"]["jws"]
            payload = JWSigner.verify_jws(jws, public_key)
            
            if payload["id"] != message["id"]:
                return False
            if payload["type"] != message["type"]:
                return False
            
            return True
            
        except Exception:
            return False
    
    @staticmethod
    def create_response(
        original_message: Dict,
        response_type: str,
        from_did: str,
        body: Dict[str, Any],
        private_key
    ) -> Dict:
        """Create response maintaining thread"""
        thid = original_message.get("thid") or original_message["id"]
        to = [original_message["from"]]
        
        return DIDCommMessaging.create_signed_message(
            type_uri=response_type,
            from_did=from_did,
            to=to,
            body=body,
            private_key=private_key,
            thid=thid
        )
