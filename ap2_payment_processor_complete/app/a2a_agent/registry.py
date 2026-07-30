"""Registry of A2A agents exposed by the payment-processor stack.

Each AgentSpec wraps existing in-repo logic. Op handlers lazy-import their
dependencies so building/serving one agent never pulls in another's stack
(e.g. the Vertex-AI-backed LLM fraud agent, or the payment-network HTTP client).

Included now: processor (fraud_preview + authorize), fraud (deterministic score),
payment_network (network authorize). Merchant + shopping live in the separate
merchant_server / involve LLM agents and are the next expansion step.
"""
from __future__ import annotations

from .base import AgentSpec, Skill


# --------------------------------------------------------------------------- #
# Op handlers (async def handler(payload: dict) -> dict)
# --------------------------------------------------------------------------- #

async def _op_fraud_preview(payload: dict) -> dict:
    from app.routes.ucp_checkout import FraudPreviewRequest, fraud_preview

    return await fraud_preview(FraudPreviewRequest(**payload))


async def _op_authorize(payload: dict) -> dict:
    from app.routes.ucp_checkout import PaymentAuthorizeRequest, authorize_payment

    return await authorize_payment(PaymentAuthorizeRequest(**payload))


async def _op_fraud_score(payload: dict) -> dict:
    """Deterministic (rules-based) fraud score — pure, no LLM, no network."""
    from app.config import settings
    from app.fraud_detection import FraudDetectionEngine

    engine = FraudDetectionEngine(threshold=settings.FRAUD_THRESHOLD)
    transaction = {
        "id": payload.get("transaction_id", "a2a"),
        "merchant_id": payload.get("merchant_id", "merchant_ucp"),
        "user_id": payload["user_id"],
        "amount": payload["amount"],
        "is_new_merchant": payload.get("is_new_merchant", False),
        "recent_transaction_count": payload.get("recent_transaction_count", 0),
    }
    mandate = {
        "id": "a2a",
        "cart_mandate_id": "a2a",
        "modality": payload.get("modality", "human_not_present"),
        "amount": payload["amount"],
        "credential_ref": payload.get("credential_ref", "visa_token_default"),
        "is_valid": payload.get("mandate_valid", False),
    }
    score, reason = engine.calculate_fraud_score(transaction, mandate)
    return {
        "fraud_score": round(score, 3),
        "reason": reason,
        "would_decline": engine.should_decline(score),
        "threshold": engine.threshold,
    }


async def _op_authorize_network(payload: dict) -> dict:
    """Route an authorized transaction to the payment network (makes a live call)."""
    from app.agent.payment_network_agent import run_payment_network_agent

    return await run_payment_network_agent(**payload)


async def _op_fraud_preview_ap2(payload: dict) -> dict:
    """Fraud preview driven by an AP2 CartMandate delivered as an A2A DataPart."""
    from fastapi import HTTPException

    from app.a2a_agent.ap2_parts import extract_mandates
    from app.routes.ucp_checkout import FraudPreviewRequest, fraud_preview

    mandates = extract_mandates(payload)
    cart = mandates.get("cart")
    if cart is None:
        raise HTTPException(422, f"expected an AP2 CartMandate DataPart; got keys {sorted(payload)}")
    total = cart.contents.payment_request.details.total.amount
    user_id = payload.get("user_id", "ap2_user")
    result = await fraud_preview(FraudPreviewRequest(user_id=user_id, amount=total.value))
    return {"currency": total.currency, "cart_id": cart.contents.id, **result}


async def _op_authorize_ap2(payload: dict) -> dict:
    """Authorize a payment from an AP2 PaymentMandate (+ optional Cart/Intent) DataPart."""
    from fastapi import HTTPException

    from app.a2a_agent.ap2_parts import ap2_to_authorize_kwargs, extract_mandates
    from app.routes.ucp_checkout import PaymentAuthorizeRequest, authorize_payment

    from app.ap2_spec.authorization import verify_payment_authorization
    from app.a2a_agent.merchant_keys import merchant_public_keys, verify_merchant_signed_cart

    mandates = extract_mandates(payload)
    payment = mandates.get("payment")
    if payment is None:
        raise HTTPException(422, f"expected an AP2 PaymentMandate DataPart; got keys {sorted(payload)}")
    cart = mandates.get("cart")
    kwargs = ap2_to_authorize_kwargs(payment, cart=cart, intent=mandates.get("intent"))

    # Cryptographically verify AP2's own authorizations when the caller supplies keys.
    user_did = payload.get("user_did")
    if payment.user_authorization and user_did:
        ok, claims = verify_payment_authorization(payment, user_did)
        if not ok:
            raise HTTPException(401, f"AP2 user_authorization invalid: {claims.get('error')}")
        kwargs["ap2_authorization_verified"] = True
    # Verify the merchant's cart attestation. Keys resolve from an explicit PEM, a
    # merchant_profile_url, or MERCHANT_UCP_URL (the merchant's /.well-known/ucp JWKs).
    if cart is not None and cart.merchant_authorization:
        keys = merchant_public_keys(payload)
        if keys:
            ok, err = verify_merchant_signed_cart(cart, keys)
            if not ok:
                raise HTTPException(401, f"AP2 merchant_authorization invalid: {err}")

    # Also accept the SD-JWT chain if the caller supplied one (either proof satisfies STRICT).
    for k in ("l2_mandate", "l3a_mandate", "l3b_checkout_hash"):
        if k in payload:
            kwargs[k] = payload[k]
    return await authorize_payment(PaymentAuthorizeRequest(**kwargs))


# --------------------------------------------------------------------------- #
# Agent specs
# --------------------------------------------------------------------------- #

PROCESSOR = AgentSpec(
    name="AP2 Payment Processor",
    description=(
        "Payment authorization, fraud scoring and AP2 mandate-chain verification, "
        "exposed over the A2A protocol."
    ),
    skills=[
        Skill(
            id="fraud_preview",
            name="Fraud preview",
            description="Fraud scores with and without a valid AP2 mandate. Read-only.",
            handler=_op_fraud_preview,
            tags=["payments", "fraud", "ap2"],
            examples=['{"op":"fraud_preview","user_id":"u1","amount":42.0}'],
        ),
        Skill(
            id="authorize",
            name="Authorize payment",
            description=(
                "Authorize a payment. Under STRICT_MANDATE_VERIFICATION the full "
                "L2/L3a/L3b mandate chain is required."
            ),
            handler=_op_authorize,
            tags=["payments", "authorization", "ap2"],
            examples=['{"op":"authorize","user_id":"u1","amount":42.0}'],
        ),
        Skill(
            id="fraud_preview_ap2",
            name="Fraud preview (AP2)",
            description="Fraud preview driven by an AP2 CartMandate carried as an A2A DataPart.",
            handler=_op_fraud_preview_ap2,
            tags=["payments", "fraud", "ap2", "mandate"],
            examples=['DataPart {"ap2.mandates.CartMandate": {...}} + {"op":"fraud_preview_ap2"}'],
        ),
        Skill(
            id="authorize_ap2",
            name="Authorize payment (AP2)",
            description="Authorize from an AP2 PaymentMandate (+Cart/Intent) carried as A2A DataParts.",
            handler=_op_authorize_ap2,
            tags=["payments", "authorization", "ap2", "mandate"],
            examples=['DataParts {"ap2.mandates.PaymentMandate": {...}} + {"op":"authorize_ap2"}'],
        ),
    ],
)

FRAUD = AgentSpec(
    name="AP2 Fraud Agent",
    description="Deterministic, rules-based transaction fraud scoring over A2A.",
    skills=[
        Skill(
            id="score",
            name="Score transaction",
            description="Return a rules-based fraud score and decline recommendation.",
            handler=_op_fraud_score,
            tags=["fraud", "risk"],
            examples=['{"op":"score","user_id":"u1","amount":42.0,"mandate_valid":true}'],
        ),
    ],
)

PAYMENT_NETWORK = AgentSpec(
    name="AP2 Payment Network Agent",
    description="Routes authorized transactions to the payment network (Global Payments).",
    skills=[
        Skill(
            id="authorize_network",
            name="Authorize on network",
            description="Submit an authorized transaction to the payment network.",
            handler=_op_authorize_network,
            tags=["payments", "network"],
            examples=['{"op":"authorize_network","transaction_id":"t1","amount":42.0,"currency":"USD"}'],
        ),
    ],
)

# name -> (spec, default port)
AGENTS: dict[str, tuple[AgentSpec, int]] = {
    "processor": (PROCESSOR, 9100),
    "fraud": (FRAUD, 9101),
    "payment_network": (PAYMENT_NETWORK, 9102),
}
