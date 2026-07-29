"""Direct merchant -> fraud -> payment orchestration.

Replaces the old DIDComm receive-chain (/agents/merchant/receive posting a signed
DIDComm message to /agents/fraud/receive to /agents/payment/receive). These agents
are co-located in this one service, so the hops are plain in-process calls now:
no DIDComm envelope, no HTTP-call-to-self. A2A stays at genuine service boundaries.

Returns the same nested shape the multi-agent orchestrators consume:
    {
      "status": "cart_created",
      "cart_data": {...},
      "fraud_result": {
        "status": "approved" | "declined",
        "risk_score": float,
        "payment_result": {"status", "authorization": {...}, "network"}  # if approved
      }
    }
"""
import logging
import uuid

from app.agent.fraud_agent import run_fraud_agent
from app.agent.merchant_agent import run_merchant_agent
from app.agent.payment_network_agent import run_payment_network_agent

logger = logging.getLogger(__name__)


async def run_purchase_chain(
    user_id: str,
    merchant_id: str,
    product_ids: list,
    product_price: float,
) -> dict:
    """Run merchant -> fraud -> payment as direct in-process calls."""
    merchant_id = merchant_id or "system_merchant"

    # 1. Merchant creates the cart.
    merchant = await run_merchant_agent(
        merchant_id=merchant_id,
        product_ids=product_ids,
        user_id=user_id,
        product_price=product_price,
    )
    cart_data = merchant["cart_data"]
    amount = cart_data["total_price"]

    # 2. Fraud scoring.
    fraud = await run_fraud_agent(
        transaction_id=f"txn_{(user_id or 'unknown')[:8]}",
        user_id=user_id,
        merchant_id=merchant_id,
        amount=amount,
        modality="human_present",
    )
    if fraud.get("recommendation") != "APPROVE":
        logger.info("[PURCHASE-CHAIN] fraud declined (risk=%s)", fraud.get("risk_score"))
        return {
            "status": "cart_created",
            "cart_data": cart_data,
            "fraud_result": {
                "status": "declined",
                "risk_score": fraud.get("risk_score"),
                "reason": "High fraud risk",
            },
        }

    # 3. Payment authorization on the network.
    payment = await run_payment_network_agent(
        transaction_id=str(uuid.uuid4()),
        amount=amount,
        currency="USD",
        credential_ref="visa_4111",
        merchant_id=merchant_id,
        product_name="Product",
        product_id=(product_ids[0] if product_ids else "prod_001"),
    )
    payment_result = {
        "status": payment["status"],
        "authorization": payment.get("authorization_result", {}),
        "network": payment.get("network"),
    }
    return {
        "status": "cart_created",
        "cart_data": cart_data,
        "fraud_result": {
            "status": "approved",
            "risk_score": fraud.get("risk_score"),
            "payment_result": payment_result,
        },
    }
