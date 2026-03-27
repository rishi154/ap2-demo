"""
UCP A2A Message Handler

Maps UCP-typed A2A messages to UCP checkout session REST calls on the
payment processor. This is the A2A transport binding for UCP.

Supported message types:
  dev.ucp.checkout.create      → POST /api/v1/ucp/checkout-sessions
  dev.ucp.checkout.get         → GET  /api/v1/ucp/checkout-sessions/{id}
  dev.ucp.checkout.update      → PUT  /api/v1/ucp/checkout-sessions/{id}
  dev.ucp.checkout.attach_ap2  → PUT  /api/v1/ucp/checkout-sessions/{id}/ap2-mandate
  dev.ucp.checkout.complete    → POST /api/v1/ucp/checkout-sessions/{id}/complete
  dev.ucp.checkout.cancel      → POST /api/v1/ucp/checkout-sessions/{id}/cancel
  dev.ucp.identity.link        → stub (Phase 8)
"""
import uuid
import httpx
import logging
from typing import Tuple

logger = logging.getLogger(__name__)

# Checkout sessions and catalog are owned by the Merchant Server
MERCHANT_BASE  = "http://localhost:8081/api/v1/ucp"
# Mandate endpoints remain on the Payment Processor
PROCESSOR_BASE = "http://localhost:8080/api/v1/ucp"

UCP_MESSAGE_TYPES = {
    "dev.ucp.checkout.create",
    "dev.ucp.checkout.get",
    "dev.ucp.checkout.update",
    "dev.ucp.checkout.attach_ap2",
    "dev.ucp.checkout.complete",
    "dev.ucp.checkout.cancel",
    "dev.ucp.identity.link",
}


def is_ucp_message(message_type: str) -> bool:
    return message_type in UCP_MESSAGE_TYPES


def _ucp_headers(from_did: str) -> dict:
    return {
        "Content-Type": "application/json",
        "UCP-Agent": f"did={from_did}",
        "Idempotency-Key": str(uuid.uuid4()),
        "Request-Id": str(uuid.uuid4()),
    }


async def route_ucp_message(message: dict) -> Tuple[bool, dict]:
    """
    Route a UCP-typed A2A message to the payment processor.
    Returns (success, result_dict).
    """
    msg_type = message.get("type")
    body = message.get("body", {})
    from_did = message.get("from", "did:key:unknown")
    headers = _ucp_headers(from_did)

    # complete calls payment_network_agent → Global Payments, needs longer timeout
    timeout = 90.0 if msg_type == "dev.ucp.checkout.complete" else 15.0
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            result = await _dispatch(client, msg_type, body, headers)
            logger.info(f"UCP message routed: {msg_type} → {result.get('status', result.get('id', 'ok'))}")
            return True, result
        except httpx.HTTPStatusError as e:
            error = {"error": True, "status_code": e.response.status_code, "detail": e.response.json()}
            logger.warning(f"UCP message failed: {msg_type} → {error}")
            return False, error
        except Exception as e:
            error = {"error": True, "detail": str(e)}
            logger.error(f"UCP message error: {msg_type} → {e}")
            return False, error


async def _dispatch(client: httpx.AsyncClient, msg_type: str, body: dict, headers: dict) -> dict:
    """Dispatch UCP message type to the correct processor endpoint."""

    # --- Checkout operations → Merchant Server ---
    if msg_type == "dev.ucp.checkout.create":
        resp = await client.post(f"{MERCHANT_BASE}/checkout-sessions", json=body, headers=headers)
        resp.raise_for_status()
        return resp.json()

    elif msg_type == "dev.ucp.checkout.get":
        session_id = body.get("session_id")
        if not session_id:
            return {"error": True, "detail": "session_id required"}
        resp = await client.get(f"{MERCHANT_BASE}/checkout-sessions/{session_id}", headers=headers)
        resp.raise_for_status()
        return resp.json()

    elif msg_type == "dev.ucp.checkout.update":
        session_id = body.pop("session_id", None)
        if not session_id:
            return {"error": True, "detail": "session_id required"}
        resp = await client.put(f"{MERCHANT_BASE}/checkout-sessions/{session_id}", json=body, headers=headers)
        resp.raise_for_status()
        return resp.json()

    elif msg_type == "dev.ucp.checkout.attach_ap2":
        session_id = body.pop("session_id", None)
        if not session_id:
            return {"error": True, "detail": "session_id required"}
        resp = await client.put(
            f"{MERCHANT_BASE}/checkout-sessions/{session_id}/ap2-mandate",
            json=body,
            headers=headers
        )
        resp.raise_for_status()
        return resp.json()

    elif msg_type == "dev.ucp.checkout.complete":
        session_id = body.pop("session_id", None)
        if not session_id:
            return {"error": True, "detail": "session_id required"}
        resp = await client.post(
            f"{MERCHANT_BASE}/checkout-sessions/{session_id}/complete",
            json=body,
            headers=headers
        )
        resp.raise_for_status()
        return resp.json()

    elif msg_type == "dev.ucp.checkout.cancel":
        session_id = body.get("session_id")
        if not session_id:
            return {"error": True, "detail": "session_id required"}
        resp = await client.post(
            f"{MERCHANT_BASE}/checkout-sessions/{session_id}/cancel",
            headers=headers
        )
        resp.raise_for_status()
        return resp.json()

    elif msg_type == "dev.ucp.identity.link":
        # Phase 8 — stub for now
        return {
            "status": "identity_link_stub",
            "message": "Identity Linking (OAuth 2.0) coming in Phase 8",
            "from_did": headers.get("UCP-Agent")
        }

    return {"error": True, "detail": f"Unknown UCP message type: {msg_type}"}
