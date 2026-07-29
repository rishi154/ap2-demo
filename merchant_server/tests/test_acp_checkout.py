"""Phase 3: ACP checkout sessions + Shared Payment Token, and the ACP->AP2 bridge.

Service-level tests are hermetic (in-memory, catalog-priced). One A2A end-to-end
test drives acp_checkout_create over the wire against the merchant agent.
"""
import asyncio
import contextlib
import json
import threading
import time

import httpx
import pytest
import uvicorn
from fastapi import HTTPException

from a2a.client import ClientConfig, create_client
from a2a.helpers import get_message_text, new_text_message
from a2a.types import Role, SendMessageRequest, TaskState

from app.a2a_agent.base import build_app
from app.a2a_agent.registry import MERCHANT
from app.acp.service import ACPCheckoutService, AP2_CART_MANDATE_DATA_KEY
from app.acp.types import (
    Address,
    Allowance,
    CompleteCheckoutRequest,
    CreateCheckoutRequest,
    Item,
    PaymentData,
)

ADDR = Address(name="Jane Doe", line_one="1 Main St", city="SF", state="CA",
               country="US", postal_code="94105")


def _create(service, qty=2, item_id="prod_001", address=ADDR):
    req = CreateCheckoutRequest(items=[Item(id=item_id, quantity=qty)], fulfillment_address=address)
    return service.create_checkout_session(req)


# --------------------------------------------------------------------------- #
# Service-level (hermetic)
# --------------------------------------------------------------------------- #

def test_create_checkout_prices_from_catalog():
    svc = ACPCheckoutService()
    session = _create(svc, qty=2)  # prod_001 = 8999 minor units
    assert session.status == "ready_for_payment"
    assert session.currency == "usd"
    assert session.line_items[0].total == 2 * 8999
    total = next(t.amount for t in session.totals if t.type == "total")
    assert total == 2 * 8999


def test_create_without_address_is_not_ready():
    svc = ACPCheckoutService()
    session = svc.create_checkout_session(
        CreateCheckoutRequest(items=[Item(id="prod_001", quantity=1)])
    )
    assert session.status == "not_ready_for_payment"


def test_session_to_ap2_cart_mandate_bridge():
    svc = ACPCheckoutService()
    session = _create(svc, qty=2)
    data = svc.session_to_ap2_cart_mandate(session)
    assert AP2_CART_MANDATE_DATA_KEY in data
    cart = data[AP2_CART_MANDATE_DATA_KEY]
    assert cart["contents"]["id"] == session.id
    assert cart["contents"]["payment_request"]["details"]["total"]["amount"]["value"] == 179.98


def test_complete_with_valid_shared_payment_token():
    svc = ACPCheckoutService()
    session = _create(svc, qty=1)  # total 8999
    total = next(t.amount for t in session.totals if t.type == "total")
    spt = svc.mint_shared_payment_token(
        Allowance(max_amount=total, currency="usd", checkout_session_id=session.id, merchant_id="m1")
    )
    result = svc.complete_checkout_session(
        session.id, CompleteCheckoutRequest(payment_data=PaymentData(token=spt.id))
    )
    assert result["status"] == "completed"
    assert result["authorization"]["amount"] == 89.99
    assert result["authorization"]["credential_ref"] == spt.id
    assert AP2_CART_MANDATE_DATA_KEY in result["ap2_cart_mandate"]
    assert svc.get_checkout_session(session.id).status == "completed"


def test_complete_rejects_insufficient_allowance():
    svc = ACPCheckoutService()
    session = _create(svc, qty=2)  # total 17998
    spt = svc.mint_shared_payment_token(
        Allowance(max_amount=100, currency="usd", checkout_session_id=session.id, merchant_id="m1")
    )
    with pytest.raises(HTTPException) as exc:
        svc.complete_checkout_session(
            session.id, CompleteCheckoutRequest(payment_data=PaymentData(token=spt.id))
        )
    assert exc.value.status_code == 402


# --------------------------------------------------------------------------- #
# A2A end-to-end
# --------------------------------------------------------------------------- #

@contextlib.contextmanager
def running_merchant(port):
    base_url = f"http://localhost:{port}"
    config = uvicorn.Config(build_app(MERCHANT, base_url), host="127.0.0.1",
                            port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                if httpx.get(f"{base_url}/.well-known/agent-card.json", timeout=1).status_code == 200:
                    break
            except Exception:
                time.sleep(0.2)
        else:
            pytest.fail("merchant agent did not start")
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_acp_checkout_create_over_a2a():
    async def _run():
        async with httpx.AsyncClient(timeout=15) as httpx_client:
            client = await create_client(
                "http://localhost:9143",
                client_config=ClientConfig(httpx_client=httpx_client, streaming=True),
            )
            payload = {
                "op": "acp_checkout_create",
                "items": [{"id": "prod_001", "quantity": 1}],
                "fulfillment_address": ADDR.model_dump(),
            }
            msg = new_text_message(json.dumps(payload), role=Role.ROLE_USER)
            state, texts = None, []
            async for resp in client.send_message(SendMessageRequest(message=msg)):
                which = resp.WhichOneof("payload")
                if which == "task":
                    state = resp.task.status.state
                    if resp.task.status.message.parts:
                        texts.append(get_message_text(resp.task.status.message))
                elif which == "status_update":
                    state = resp.status_update.status.state
                    if resp.status_update.status.message.parts:
                        texts.append(get_message_text(resp.status_update.status.message))
                elif which == "message":
                    texts.append(get_message_text(resp.message))
            return state, texts

    with running_merchant(9143):
        state, texts = asyncio.run(_run())
    assert state == TaskState.TASK_STATE_COMPLETED
    session = next((json.loads(t) for t in texts if t and "line_items" in t), None)
    assert session is not None, f"no session: {texts}"
    assert session["status"] == "ready_for_payment"
    assert session["currency"] == "usd"
