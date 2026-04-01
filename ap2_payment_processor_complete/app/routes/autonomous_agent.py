"""Flow 5 — UCP + Agent (Autonomous Mode).

The browser builds an L2 IntentMandate with the shopping agent's public key
in cnf.jwk (true delegation), then calls this endpoint.  The agent:

  1. Fetches real UCP catalog from the Merchant Server
  2. Uses Gemini LLM to select the best matching product
  3. Creates a UCP checkout session (AP2 mode)
  4. Builds L3a + L3b SD-JWTs signed by the agent's own key
  5. Completes the session with the full VI chain:
       L1 (user payment credential)
       L2 (user→agent delegation, already registered)
       L3a (PaymentMandate, agent-signed)
       L3b (CheckoutMandate, agent-signed)

The Merchant verifies L3b and the Processor verifies L2+L3a+cross-reference.
"""
import asyncio
import json
import logging
from typing import Optional

import httpx
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.agent.agent_key_loader import load_agent_keys
from app.agent.sd_jwt_builder import build_l3_mandates
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()

MERCHANT_URL = "http://localhost:8081/api/v1/ucp"


# ---------------------------------------------------------------------------
# Request model
# ---------------------------------------------------------------------------

class AutonomousRequest(BaseModel):
    user_did: str
    intent: str
    max_price: float
    l2_mandate: str              # SD-JWT built by browser with agent's cnf.jwk
    intent_mandate_id: str       # ID returned by /mandates/intent registration
    payment_credential: Optional[str] = None   # L1 SD-JWT from browser


# ---------------------------------------------------------------------------
# LLM product selection — reuses Gemini from langgraph_agent
# ---------------------------------------------------------------------------

def _select_product_with_llm(products: list, intent: str, max_price: float) -> dict:
    """Ask Gemini to pick the best product.  Falls back to cheapest on error."""
    try:
        from app.agent.langgraph_agent import call_llm
        import json as _json

        product_list = _json.dumps([
            {"id": p["id"], "title": p["title"],
             "price": (p.get("price_range", {}).get("min", {}).get("amount") or 0) / 100}
            for p in products
        ], indent=2)

        result_text = call_llm(
            f"A user wants: \"{intent}\" with budget ${max_price}.\n"
            f"Products available:\n{product_list}\n"
            "Return JSON with a single key: selected_id (the product id string). "
            "Respond with ONLY the JSON object."
        )
        selected_id = _json.loads(result_text).get("selected_id")
        match = next((p for p in products if p["id"] == selected_id), None)
        if match:
            return match
    except Exception as exc:
        logger.warning(f"[AUTONOMOUS] LLM product selection failed: {exc}")

    # Fallback: cheapest product within budget
    within = [
        p for p in products
        if (p.get("price_range", {}).get("min", {}).get("amount") or 0) / 100 <= max_price
    ]
    return min(within or products,
               key=lambda p: (p.get("price_range", {}).get("min", {}).get("amount") or 0))


# ---------------------------------------------------------------------------
# Streaming endpoint
# ---------------------------------------------------------------------------

@router.post("/agents/ucp-autonomous-stream")
async def ucp_autonomous_stream(req: AutonomousRequest):
    """Stream Flow 5 progress — autonomous agent with real VI delegation."""

    async def generate():
        def sse(phase: str, status: str, message: str, **extra) -> str:
            return f"data: {json.dumps({'phase': phase, 'status': status, 'message': message, **extra})}\n\n"

        try:
            # ── Load agent keys ────────────────────────────────────────────
            yield sse("init", "running", "Loading agent keys...")
            await asyncio.sleep(0.05)

            try:
                agent_keys = load_agent_keys("system_shopping_agent")
            except Exception as exc:
                yield sse("init", "failed", f"Agent not initialised: {exc}")
                return

            agent_did         = agent_keys["agent_did"]
            agent_private_key = agent_keys["private_key"]
            yield sse("init", "completed", f"✓ Agent ready — {agent_did[:40]}...")
            await asyncio.sleep(0.05)

            # ── Step 1: Fetch UCP catalog ──────────────────────────────────
            yield sse("catalog", "running", "Searching real UCP catalog...")
            await asyncio.sleep(0.05)

            async with httpx.AsyncClient(timeout=15.0) as client:
                cat_resp = await client.post(
                    f"{MERCHANT_URL}/catalog/search",
                    json={"pagination": {"limit": 20}}
                )
            if not cat_resp.is_success:
                yield sse("catalog", "failed", f"Catalog fetch failed: {cat_resp.status_code}")
                return

            products = cat_resp.json().get("products", [])
            if not products:
                yield sse("catalog", "failed", "Catalog returned no products")
                return

            yield sse("catalog", "completed",
                      f"✓ Found {len(products)} products in UCP catalog",
                      product_count=len(products))
            await asyncio.sleep(0.05)

            # ── Step 2: AI product selection ───────────────────────────────
            yield sse("select", "running", f"Asking Gemini to select best match for \"{req.intent}\"...")
            await asyncio.sleep(0.05)

            selected = await asyncio.get_event_loop().run_in_executor(
                None, _select_product_with_llm, products, req.intent, req.max_price
            )

            price_cents = selected.get("price_range", {}).get("min", {}).get("amount") or 0
            price_float = price_cents / 100
            product_title   = selected.get("title", "Product")
            product_id      = selected.get("id", "unknown")
            product_merchant = selected.get("metadata", {}).get("merchant", "system_merchant")

            yield sse("select", "completed",
                      f"✓ Selected: {product_title} — ${price_float}",
                      product={"id": product_id, "title": product_title, "price": price_float})
            await asyncio.sleep(0.05)

            # ── Step 3: Create UCP checkout session (AP2 mode) ────────────
            yield sse("session", "running", "Creating UCP checkout session (AP2 mode)...")
            await asyncio.sleep(0.05)

            line_items = [{"id": product_id, "name": product_title,
                           "quantity": 1, "unit_price": price_float}]

            async with httpx.AsyncClient(timeout=15.0) as client:
                sess_resp = await client.post(
                    f"{MERCHANT_URL}/checkout-sessions",
                    json={
                        "line_items": line_items,
                        "buyer":   {"user_id": req.user_did, "user_did": req.user_did},
                        "payment": {"handler": "ap2", "modality": "human_not_present"},
                        "ap2_mode": True,
                    },
                    headers={
                        "Content-Type":   "application/json",
                        # Agent DID — not user DID — so merchant verifies L3b against agent's key
                        "UCP-Agent":      f'did="{agent_did}"',
                        "Idempotency-Key": f"auto-{product_id}-{req.user_did[:8]}",
                        "Request-Id":      f"flow5-sess-{product_id}",
                    }
                )
            if not sess_resp.is_success:
                yield sse("session", "failed", f"Session creation failed: {sess_resp.text[:200]}")
                return

            session = sess_resp.json()
            session_id = session["id"]

            yield sse("session", "completed",
                      f"✓ Session {session_id} — mandate binding enabled",
                      session_id=session_id)
            await asyncio.sleep(0.05)

            # ── Step 4: Attach AP2 mandate chain ─────────────────────────
            yield sse("attach", "running", "Attaching intent + cart mandate chain to session...")
            await asyncio.sleep(0.05)

            # Register cart mandate on processor
            async with httpx.AsyncClient(timeout=15.0) as client:
                cart_resp = await client.post(
                    f"http://localhost:{settings.PORT}/api/v1/ucp/mandates/cart",
                    json={
                        "user_did":          req.user_did,
                        "merchant_id":       product_merchant,
                        "items":             [{"product_id": product_id, "name": product_title,
                                               "price": price_float, "quantity": 1}],
                        "total_price":       price_float,
                        "intent_mandate_id": req.intent_mandate_id,
                    },
                    headers={
                        "Content-Type": "application/json",
                        "UCP-Agent":    f'did="{req.user_did}"',
                    }
                )
            if not cart_resp.is_success:
                yield sse("attach", "failed", f"Cart mandate failed: {cart_resp.text[:200]}")
                return
            cart_mandate_id = cart_resp.json()["mandate_id"]

            # Attach mandate chain to session
            async with httpx.AsyncClient(timeout=15.0) as client:
                attach_resp = await client.put(
                    f"{MERCHANT_URL}/checkout-sessions/{session_id}/ap2-mandate",
                    json={
                        "cart_mandate_id":   cart_mandate_id,
                        "intent_mandate_id": req.intent_mandate_id,
                        "modality":          "human_not_present",
                        "credential_ref":    "sd-jwt-payment-credential" if req.payment_credential else "visa_token_default",
                    },
                    headers={
                        "Content-Type": "application/json",
                        "UCP-Agent":    f'did="{req.user_did}"',
                    }
                )
            if not attach_resp.is_success:
                yield sse("attach", "failed", f"Mandate attachment failed: {attach_resp.text[:200]}")
                return

            yield sse("attach", "completed",
                      f"✓ AP2 chain attached — intent {req.intent_mandate_id[:16]}... / cart {cart_mandate_id[:16]}...",
                      cart_mandate_id=cart_mandate_id)
            await asyncio.sleep(0.05)

            # ── Step 5: Agent builds L3a + L3b with its own key ───────────
            yield sse("mandates", "running",
                      "Agent signing L3a (PaymentMandate) + L3b (CheckoutMandate) with its own key...")
            await asyncio.sleep(0.05)

            amount_minor = int(price_cents)
            l3_result = await asyncio.get_event_loop().run_in_executor(
                None,
                build_l3_mandates,
                session_id,
                product_title,
                amount_minor,
                req.l2_mandate,
                agent_did,
                agent_private_key,
            )

            l3a            = l3_result["l3a"]
            l3b            = l3_result["l3b"]
            transaction_id = l3_result["transaction_id"]

            yield sse("mandates", "completed",
                      f"✓ L3a + L3b signed by agent key (txn={transaction_id[:16]}...)\n"
                      f"  cross-reference: sha256(transaction_id) == L3b.checkout_hash",
                      transaction_id=transaction_id)
            await asyncio.sleep(0.05)

            # ── Step 6: Complete session — full VI chain ──────────────────
            yield sse("complete", "running",
                      "Completing session — Merchant verifies L3b, Processor verifies L2+L3a+cross-ref...")
            await asyncio.sleep(0.05)

            complete_body = {
                "payment": {
                    "handler":            "ap2",
                    "modality":           "human_not_present",
                    "payment_credential": req.payment_credential,
                    "l2_mandate":         req.l2_mandate,
                    "l3a_mandate":        l3a,
                    "l3b_mandate":        l3b,
                }
            }

            async with httpx.AsyncClient(timeout=90.0) as client:
                complete_resp = await client.post(
                    f"{MERCHANT_URL}/checkout-sessions/{session_id}/complete",
                    json=complete_body,
                    headers={
                        "Content-Type": "application/json",
                        "UCP-Agent":    f'did="{req.user_did}"',
                    }
                )

            if not complete_resp.is_success:
                err = complete_resp.text[:300]
                yield sse("complete", "failed", f"Session complete failed ({complete_resp.status_code}): {err}")
                return

            completed = complete_resp.json()

            if completed.get("status") == "canceled":
                yield sse("complete", "failed",
                          f"Declined — {completed.get('decline_reason', 'fraud score exceeded threshold')}",
                          decline_reason=completed.get("decline_reason"),
                          fraud_score=completed.get("fraud_score"))
                return

            order = completed.get("order", {})
            yield sse("complete", "completed",
                      f"✓ Authorized — {(order.get('network') or 'visa').upper()} "
                      f"auth {order.get('authorization_code', 'N/A')} "
                      f"fraud score {order.get('fraud_score', 'N/A')}",
                      order=order)
            await asyncio.sleep(0.05)

            # ── Final result ──────────────────────────────────────────────
            yield sse("done", "success",
                      f"✓ Order confirmed — {product_title} ${price_float}",
                      result={
                          "product":          product_title,
                          "price":            price_float,
                          "session_id":       session_id,
                          "transaction_id":   order.get("transaction_id", transaction_id),
                          "authorization_code": order.get("authorization_code"),
                          "network":          order.get("network"),
                          "fraud_score":      order.get("fraud_score"),
                          "order_id":         order.get("order_id"),
                          "totals":           completed.get("totals"),
                          "agent_did":        agent_did,
                          "intent_mandate_id": req.intent_mandate_id,
                          "cart_mandate_id":  cart_mandate_id,
                          "vi_chain": "L2(user→agent) + L3a(agent-signed) + L3b(agent-signed) + cross-ref ✓"
                      })

        except Exception as exc:
            logger.error(f"[AUTONOMOUS-STREAM] {exc}", exc_info=True)
            yield sse("error", "failed", str(exc))

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
