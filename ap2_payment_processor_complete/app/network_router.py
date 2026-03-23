"""Payment network routing"""
from typing import Dict, Tuple
from enum import Enum
import json
from datetime import datetime, timezone

class PaymentNetwork(str, Enum):
    VISA = "visa"
    MASTERCARD = "mastercard"
    AMEX = "amex"

class NetworkRouter:
    def __init__(self, network_endpoints: Dict[str, str] = None):
        self.network_endpoints = network_endpoints or {
            "visa": "https://api.visa.com/authorize",
            "mastercard": "https://api.mastercard.com/authorize",
            "amex": "https://api.amex.com/authorize"
        }

    def determine_network(self, mandate: Dict) -> PaymentNetwork:
        """Determine which network based on credential"""
        credential = mandate.get("credential_ref", "").lower()

        if "visa" in credential or "4111" in credential:
            return PaymentNetwork.VISA
        elif "mastercard" in credential or "5555" in credential:
            return PaymentNetwork.MASTERCARD
        elif "amex" in credential or "378" in credential:
            return PaymentNetwork.AMEX
        else:
            return PaymentNetwork.VISA

    def build_authorization_message(self, transaction: Dict, mandate: Dict) -> Dict:
        """Build authorization message with mandate metadata"""
        auth_msg = {
            "message_type": "0200",
            "processing_code": "000000",
            "amount": f"{int(transaction['amount'] * 100):012d}",
            "merchant_id": transaction.get("merchant_id"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "mandate_metadata": {
                "mandate_id": mandate.get("id"),
                "modality": mandate.get("modality"),
                "mandate_valid": mandate.get("is_valid"),
                "cart_mandate_ref": mandate.get("cart_mandate_id")
            }
        }
        return auth_msg

    async def route_transaction(self, transaction: Dict, mandate: Dict) -> Tuple[bool, Dict]:
        """Route to payment network (mock implementation)"""
        network = self.determine_network(mandate)
        auth_msg = self.build_authorization_message(transaction, mandate)

        # Mock network response
        return True, {
            "transaction_id": transaction.get("id"),
            "network": network.value,
            "status": "authorized",
            "message": "Simulated authorization"
        }
