"""Mandate validation logic"""
from typing import Dict, Tuple, List

class MandateValidator:
    def __init__(self):
        pass

    def validate_intent_mandate(self, mandate: Dict) -> Tuple[bool, List[str]]:
        """Validate Intent Mandate"""
        errors = []
        required = ["user_id", "intent_text", "conditions", "signature"]

        for field in required:
            if field not in mandate:
                errors.append(f"Missing required field: {field}")

        if mandate.get("conditions") and not isinstance(mandate.get("conditions"), dict):
            errors.append("Conditions must be a dictionary")

        return len(errors) == 0, errors

    def validate_cart_mandate(self, mandate: Dict) -> Tuple[bool, List[str]]:
        """Validate Cart Mandate with dual signatures"""
        errors = []
        required = ["merchant_id", "user_id", "items", "total_price", 
                   "merchant_signature", "user_signature"]

        for field in required:
            if field not in mandate:
                errors.append(f"Missing required field: {field}")

        if not isinstance(mandate.get("items"), list) or len(mandate.get("items", [])) == 0:
            errors.append("Items must be non-empty list")
        else:
            for idx, item in enumerate(mandate["items"]):
                if "price" not in item or not isinstance(item["price"], (int, float)):
                    errors.append(f"Item {idx} missing or invalid price")

        # Verify total price
        calculated = sum(item.get("price", 0) * item.get("quantity", 1) 
                        for item in mandate.get("items", []))
        if abs(calculated - mandate.get("total_price", 0)) > 0.01:
            errors.append(f"Total mismatch: {calculated} vs {mandate['total_price']}")

        return len(errors) == 0, errors

    def validate_payment_mandate(self, mandate: Dict) -> Tuple[bool, List[str]]:
        """Validate Payment Mandate"""
        errors = []
        required = ["cart_mandate_id", "modality", "amount", "credential_ref"]

        for field in required:
            if field not in mandate:
                errors.append(f"Missing required field: {field}")

        if mandate.get("modality") not in ["human_present", "human_not_present"]:
            errors.append("Invalid modality: must be human_present or human_not_present")

        return len(errors) == 0, errors
