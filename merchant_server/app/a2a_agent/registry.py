"""A2A agents hosted by the merchant server: merchant (catalog) + shopping.

- Merchant wraps the in-memory catalog (pure, hermetic). Checkout-session ops need
  UCP-auth context and are deferred to the ACP rework (Phase 3).
- Shopping's find_products is an A2A *client* of the merchant agent — the first
  real agent-to-agent hop in this stack. Merchant URL from MERCHANT_A2A_URL.
"""
from __future__ import annotations

import json
import os

from .base import AgentSpec, Skill


# --------------------------------------------------------------------------- #
# Merchant op handlers (wrap the in-repo catalog)
# --------------------------------------------------------------------------- #

async def _op_catalog_search(payload: dict) -> dict:
    from app.routes.catalog import CatalogSearchRequest, catalog_search

    return await catalog_search(CatalogSearchRequest(**payload))


async def _op_catalog_lookup(payload: dict) -> dict:
    from app.routes.catalog import CatalogLookupRequest, catalog_lookup

    return await catalog_lookup(CatalogLookupRequest(**payload))


# --- ACP checkout (shared, in-process session store) ------------------------

import os  # noqa: E402

from app.acp.service import ACPCheckoutService  # noqa: E402
from app.acp.store import SqliteSessionStore  # noqa: E402

# Durable ACP sessions when ACP_DB_PATH is set (needed for multi-worker deployments);
# in-memory otherwise. Sessions/tokens then survive restarts and are shared across workers.
_acp_db = os.getenv("ACP_DB_PATH")
_ACP = ACPCheckoutService(store=SqliteSessionStore(_acp_db) if _acp_db else None)


async def _op_acp_checkout_create(payload: dict) -> dict:
    from app.acp.types import CreateCheckoutRequest

    session = _ACP.create_checkout_session(CreateCheckoutRequest(**payload))
    return session.model_dump(mode="json", exclude_none=True)


async def _op_acp_checkout_get(payload: dict) -> dict:
    session = _ACP.get_checkout_session(payload["checkout_session_id"])
    return session.model_dump(mode="json", exclude_none=True)


async def _op_acp_checkout_complete(payload: dict) -> dict:
    from app.acp.types import CompleteCheckoutRequest

    session_id = payload["checkout_session_id"]
    complete = CompleteCheckoutRequest(**payload["complete"])
    return _ACP.complete_checkout_session(session_id, complete)


# --- UCP checkout over A2A (dev.ucp.shopping.checkout via UCP's A2A transport) -----
# Delegates to the same session core the REST route uses, so the UCP checkout
# capability is served identically over REST and A2A.

async def _op_ucp_checkout_create(payload: dict) -> dict:
    from app.routes.sessions import CreateCheckoutRequest, create_ucp_session

    ucp_agent = payload.pop("ucp_agent", None)
    return create_ucp_session(CreateCheckoutRequest(**payload), ucp_agent=ucp_agent)


async def _op_ucp_checkout_get(payload: dict) -> dict:
    from app.routes.sessions import get_ucp_session

    return get_ucp_session(payload["session_id"])


async def _op_ucp_checkout_cancel(payload: dict) -> dict:
    from app.routes.sessions import cancel_ucp_session

    return cancel_ucp_session(payload["session_id"])


# --------------------------------------------------------------------------- #
# Shopping op handler (A2A client of the merchant agent)
# --------------------------------------------------------------------------- #

async def _op_find_products(payload: dict) -> dict:
    """Discover products by delegating to the merchant agent over A2A."""
    import httpx
    from a2a.client import ClientConfig, create_client
    from a2a.helpers import get_message_text, new_text_message
    from a2a.types import Role, SendMessageRequest

    merchant_url = os.getenv("MERCHANT_A2A_URL", "http://localhost:9110")
    query = payload.get("query")

    search_args = {"op": "catalog_search"}
    if query is not None:
        search_args["query"] = query
    if "filters" in payload:
        search_args["filters"] = payload["filters"]

    async with httpx.AsyncClient(timeout=15) as httpx_client:
        client = await create_client(
            merchant_url,
            client_config=ClientConfig(httpx_client=httpx_client, streaming=True),
        )
        msg = new_text_message(json.dumps(search_args), role=Role.ROLE_USER)
        texts: list[str] = []
        async for resp in client.send_message(SendMessageRequest(message=msg)):
            which = resp.WhichOneof("payload")
            if which == "task" and resp.task.status.message.parts:
                texts.append(get_message_text(resp.task.status.message))
            elif which == "status_update" and resp.status_update.status.message.parts:
                texts.append(get_message_text(resp.status_update.status.message))
            elif which == "message":
                texts.append(get_message_text(resp.message))

    catalog = next((json.loads(t) for t in texts if t and "products" in t), None)
    products = (catalog or {}).get("products", [])
    return {
        "query": query,
        "count": len(products),
        "products": [
            {"id": p.get("id"), "title": p.get("title"), "price_range": p.get("price_range")}
            for p in products
        ],
        "via": "a2a:merchant.catalog_search",
    }


# --------------------------------------------------------------------------- #
# Agent specs
# --------------------------------------------------------------------------- #

MERCHANT = AgentSpec(
    name="AP2 Merchant Agent",
    description="Product catalog search and lookup over A2A (the merchant owns pricing).",
    skills=[
        Skill(
            id="catalog_search",
            name="Search catalog",
            description="Search the merchant product catalog by query and filters.",
            handler=_op_catalog_search,
            tags=["shopping", "catalog"],
            examples=['{"op":"catalog_search","query":"shoes"}'],
        ),
        Skill(
            id="catalog_lookup",
            name="Lookup products",
            description="Fetch specific products by id.",
            handler=_op_catalog_lookup,
            tags=["shopping", "catalog"],
            examples=['{"op":"catalog_lookup","ids":["prod_001"]}'],
        ),
        Skill(
            id="acp_checkout_create",
            name="ACP: create checkout session",
            description="Create an ACP checkout session (priced from the catalog).",
            handler=_op_acp_checkout_create,
            tags=["checkout", "acp"],
            examples=['{"op":"acp_checkout_create","items":[{"id":"prod_001","quantity":1}]}'],
        ),
        Skill(
            id="acp_checkout_get",
            name="ACP: get checkout session",
            description="Fetch an ACP checkout session by id.",
            handler=_op_acp_checkout_get,
            tags=["checkout", "acp"],
            examples=['{"op":"acp_checkout_get","checkout_session_id":"cs_..."}'],
        ),
        Skill(
            id="acp_checkout_complete",
            name="ACP: complete checkout",
            description="Complete an ACP checkout with a Shared Payment Token; maps to authorization + AP2 cart.",
            handler=_op_acp_checkout_complete,
            tags=["checkout", "acp", "payment"],
            examples=['{"op":"acp_checkout_complete","checkout_session_id":"cs_...","complete":{"payment_data":{"token":"vt_..."}}}'],
        ),
        Skill(
            id="ucp_checkout_create",
            name="UCP: create checkout session",
            description="dev.ucp.shopping.checkout over A2A — create a UCP checkout session.",
            handler=_op_ucp_checkout_create,
            tags=["checkout", "ucp"],
            examples=['{"op":"ucp_checkout_create","line_items":[{"id":"prod_001","name":"Shoes","quantity":1,"unit_price":89.99}]}'],
        ),
        Skill(
            id="ucp_checkout_get",
            name="UCP: get checkout session",
            description="dev.ucp.shopping.checkout over A2A — fetch a UCP checkout session.",
            handler=_op_ucp_checkout_get,
            tags=["checkout", "ucp"],
            examples=['{"op":"ucp_checkout_get","session_id":"cs_..."}'],
        ),
        Skill(
            id="ucp_checkout_cancel",
            name="UCP: cancel checkout session",
            description="dev.ucp.shopping.checkout over A2A — cancel a UCP checkout session.",
            handler=_op_ucp_checkout_cancel,
            tags=["checkout", "ucp"],
            examples=['{"op":"ucp_checkout_cancel","session_id":"cs_..."}'],
        ),
    ],
)

SHOPPING = AgentSpec(
    name="AP2 Shopping Agent",
    description="User-side shopping orchestrator; finds products via the merchant agent over A2A.",
    skills=[
        Skill(
            id="find_products",
            name="Find products",
            description="Find products for the user by delegating to the merchant agent.",
            handler=_op_find_products,
            tags=["shopping", "orchestration", "a2a"],
            examples=['{"op":"find_products","query":"shoes"}'],
        ),
    ],
)

# name -> (spec, default port)
AGENTS: dict[str, tuple[AgentSpec, int]] = {
    "merchant": (MERCHANT, 9110),
    "shopping": (SHOPPING, 9111),
}
