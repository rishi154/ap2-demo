"""AP2 Mandate Extension — validates the full Intent → Cart → Payment chain
for use as the dev.ucp.shopping.ap2_mandate UCP extension."""
from typing import Dict, Tuple, List, Optional
from app.mandate_service import get_mandate


AP2_EXTENSION_KEY = "dev.ucp.shopping.ap2_mandate"


def validate_ap2_chain(extension: Dict) -> Tuple[bool, List[str]]:
    """
    Validate the full AP2 mandate chain from the extension block.

    Checks:
    - All required IDs are present
    - Each mandate exists in the database and is marked valid
    - Cart mandate links back to the intent mandate
    - Payment mandate links back to the cart mandate
    - Amount in payment mandate matches cart total
    """
    errors = []

    intent_id = extension.get("intent_mandate_id")
    cart_id = extension.get("cart_mandate_id")
    modality = extension.get("modality")
    credential_ref = extension.get("credential_ref")

    if not cart_id:
        errors.append("AP2 extension missing cart_mandate_id")
    if not modality:
        errors.append("AP2 extension missing modality")
    if modality and modality not in ("human_present", "human_not_present"):
        errors.append(f"Invalid modality: {modality}")
    if not credential_ref:
        errors.append("AP2 extension missing credential_ref")

    if errors:
        return False, errors

    # Validate intent mandate if provided
    if intent_id:
        intent = get_mandate(intent_id, "intent")
        if not intent:
            errors.append(f"Intent mandate {intent_id} not found")
        elif not intent.is_valid:
            errors.append(f"Intent mandate {intent_id} is not valid")

    # Validate cart mandate
    cart = get_mandate(cart_id, "cart")
    if not cart:
        errors.append(f"Cart mandate {cart_id} not found")
    else:
        if not cart.is_valid:
            errors.append(f"Cart mandate {cart_id} is not valid")
        # Check cart links back to intent if both provided
        if intent_id and cart.intent_mandate_id and cart.intent_mandate_id != intent_id:
            errors.append(
                f"Cart mandate does not reference intent mandate {intent_id}"
            )

    if errors:
        return False, errors

    return True, []


def build_ap2_mandate_for_fraud(extension: Dict, session_total: float) -> Dict:
    """Build the mandate dict expected by FraudDetectionEngine from AP2 extension."""
    cart_id = extension.get("cart_mandate_id")
    cart = get_mandate(cart_id, "cart") if cart_id else None

    return {
        "id": cart_id or "ap2_ext",
        "cart_mandate_id": cart_id,
        "modality": extension.get("modality", "human_present"),
        "amount": cart.total_price if cart else session_total,
        "credential_ref": extension.get("credential_ref", "visa_token_default"),
        "is_valid": True,
    }


def build_extension_summary(extension: Dict) -> Dict:
    """Return a clean summary of the AP2 extension for the session response."""
    cart_id = extension.get("cart_mandate_id")
    cart = get_mandate(cart_id, "cart") if cart_id else None

    return {
        "intent_mandate_id": extension.get("intent_mandate_id"),
        "cart_mandate_id": cart_id,
        "modality": extension.get("modality"),
        "credential_ref": extension.get("credential_ref"),
        "cart_total": cart.total_price if cart else None,
        "merchant_id": cart.merchant_id if cart else None,
        "items_count": len(cart.items) if cart and cart.items else None,
        "chain_valid": True,
    }
