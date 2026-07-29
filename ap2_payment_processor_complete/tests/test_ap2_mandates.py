"""Phase 2 tests: AP2 W3C-VC mandates as the wire form, carried over A2A DataParts.

- Pure: mandate <-> A2A DataPart round-trip (correct ap2.mandates.* keys, re-parse);
  AP2 PaymentMandate -> processor authorize kwargs adapter.
- A2A end-to-end: an AP2 CartMandate DataPart drives the processor's fraud preview;
  an AP2 PaymentMandate DataPart drives authorize (STRICT -> handled 422, hermetic).
"""
import asyncio
import contextlib
import json
import threading
import time

import httpx
import pytest
import uvicorn

from a2a.client import ClientConfig, create_client
from a2a.helpers import get_data_parts, get_message_text, new_text_message
from a2a.types import Role, SendMessageRequest, TaskState

from app.config import settings
from app.a2a_agent.base import build_app
from app.a2a_agent.ap2_parts import (
    ap2_to_authorize_kwargs,
    extract_mandates,
    mandate_parts,
    mandate_to_data_part,
)
from app.a2a_agent.registry import PROCESSOR
from app.ap2_spec import CART_MANDATE_DATA_KEY, CartMandate
from app.ap2_spec.builders import build_cart_mandate, build_payment_mandate


# --------------------------------------------------------------------------- #
# Pure unit tests
# --------------------------------------------------------------------------- #

def test_mandate_datapart_roundtrip():
    cart = build_cart_mandate("cart_1", "Acme", 42.50, currency="USD")
    part = mandate_to_data_part(cart)

    # Correct AP2 data key on the wire.
    [data] = get_data_parts([part])
    assert CART_MANDATE_DATA_KEY in data

    # Re-parses back into the same CartMandate.
    parsed = extract_mandates(data)["cart"]
    assert isinstance(parsed, CartMandate)
    assert parsed.contents.id == "cart_1"
    assert parsed.contents.payment_request.details.total.amount.value == 42.50


def test_ap2_to_authorize_kwargs():
    cart = build_cart_mandate("cart_2", "Acme", 99.0, currency="USD",
                              user_cart_confirmation_required=False)
    payment = build_payment_mandate("pm_1", cart, payer_email="u@example.com")

    kwargs = ap2_to_authorize_kwargs(payment, cart=cart)
    assert kwargs["amount"] == 99.0
    assert kwargs["currency"] == "USD"
    assert kwargs["merchant_id"] == "Acme"
    assert kwargs["user_id"] == "u@example.com"
    assert kwargs["modality"] == "human_not_present"  # confirmation not required


# --------------------------------------------------------------------------- #
# A2A end-to-end
# --------------------------------------------------------------------------- #

@contextlib.contextmanager
def running_processor(port):
    base_url = f"http://localhost:{port}"
    config = uvicorn.Config(build_app(PROCESSOR, base_url), host="127.0.0.1",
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
            pytest.fail("processor did not start")
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5)


async def _send_with_mandates(base_url, op, *mandates):
    async with httpx.AsyncClient(timeout=15) as httpx_client:
        client = await create_client(
            base_url, client_config=ClientConfig(httpx_client=httpx_client, streaming=True)
        )
        msg = new_text_message(json.dumps({"op": op}), role=Role.ROLE_USER)
        msg.parts.extend(mandate_parts(*mandates))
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


def _first(texts, key):
    return next((json.loads(t) for t in texts if t and key in t), None)


def test_fraud_preview_ap2_over_a2a():
    """An AP2 CartMandate DataPart drives the processor's fraud preview, end to end."""
    cart = build_cart_mandate("cart_e2e", "Acme", 42.0)
    with running_processor(9140):
        state, texts = asyncio.run(
            _send_with_mandates("http://localhost:9140", "fraud_preview_ap2", cart)
        )
    assert state == TaskState.TASK_STATE_COMPLETED
    result = _first(texts, "fraud_score_without_ap2")
    assert result is not None, f"no fraud result: {texts}"
    assert result["cart_id"] == "cart_e2e"
    assert result["currency"] == "USD"


def test_authorize_ap2_strict_rejects_without_sdjwt_chain():
    """AP2 PaymentMandate reaches authorize; STRICT rejects it (no SD-JWT chain) -> failed."""
    cart = build_cart_mandate("cart_auth", "Acme", 10.0, user_cart_confirmation_required=False)
    payment = build_payment_mandate("pm_auth", cart, payer_email="u@example.com")
    original = settings.STRICT_MANDATE_VERIFICATION
    settings.STRICT_MANDATE_VERIFICATION = True
    try:
        with running_processor(9141):
            state, texts = asyncio.run(
                _send_with_mandates("http://localhost:9141", "authorize_ap2", payment, cart)
            )
    finally:
        settings.STRICT_MANDATE_VERIFICATION = original
    assert state == TaskState.TASK_STATE_FAILED
    err = _first(texts, "error")
    assert err is not None and err["status_code"] == 422
    assert "strict_mandate_verification is on" in str(err["error"]).lower()


def test_authorize_ap2_rejects_invalid_user_authorization():
    """A tampered AP2 user_authorization is rejected over the wire, before any network."""
    from cryptography.hazmat.primitives.asymmetric import ec
    from app.ap2_spec.authorization import public_key_to_did_key, sign_payment_authorization

    priv = ec.generate_private_key(ec.SECP256R1())
    user_did = public_key_to_did_key(priv.public_key())
    cart = build_cart_mandate("cart_bad", "Acme", 10.0, user_cart_confirmation_required=False)
    payment = build_payment_mandate("pm_bad", cart, payer_email="u@example.com")
    sign_payment_authorization(payment, user_did, priv)
    # Tamper the amount after signing -> binding check must fail at the processor.
    payment.payment_mandate_contents.payment_details_total.amount.value = 9999.0

    async def _run():
        async with httpx.AsyncClient(timeout=15) as httpx_client:
            client = await create_client(
                "http://localhost:9142",
                client_config=ClientConfig(httpx_client=httpx_client, streaming=True),
            )
            msg = new_text_message(
                json.dumps({"op": "authorize_ap2", "user_did": user_did}), role=Role.ROLE_USER
            )
            msg.parts.extend(mandate_parts(payment, cart))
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

    with running_processor(9142):
        state, texts = asyncio.run(_run())
    assert state == TaskState.TASK_STATE_FAILED
    err = _first(texts, "error")
    assert err is not None and "user_authorization invalid" in str(err["error"]).lower()
