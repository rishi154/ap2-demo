"""UCP checkout sessions are shared/durable across processes when UCP_DB_PATH is set,
so a session created over one transport (A2A agent process) is visible over another
(REST process). Fixes the separate-in-memory-store gap from the #5 A2A binding.
"""
from app.ucp.session_store import InMemorySessionStore, SqliteSessionStore
from app.routes import sessions
from app.routes.sessions import CreateCheckoutRequest, LineItem, create_ucp_session, get_ucp_session


def test_sqlite_store_shares_across_instances(tmp_path):
    db = str(tmp_path / "ucp.db")
    a = SqliteSessionStore(db)
    a["cs_1"] = {"id": "cs_1", "status": "incomplete"}

    # A separate instance on the same DB (= another process/worker) sees it.
    b = SqliteSessionStore(db)
    assert "cs_1" in b
    assert b["cs_1"]["status"] == "incomplete"
    assert "cs_missing" not in b


def test_created_session_is_visible_to_a_fresh_store(tmp_path, monkeypatch):
    db = str(tmp_path / "ucp.db")
    # Create via one store instance (e.g. the A2A agent process).
    monkeypatch.setattr(sessions, "checkout_sessions", SqliteSessionStore(db))
    created = create_ucp_session(
        CreateCheckoutRequest(line_items=[LineItem(id="prod_001", name="Shoes", unit_price=89.99, quantity=2)])
    )
    sid = created["id"]

    # Retrieve via a fresh store instance on the same DB (e.g. the REST process).
    monkeypatch.setattr(sessions, "checkout_sessions", SqliteSessionStore(db))
    fetched = get_ucp_session(sid)
    assert fetched["id"] == sid
    assert fetched["line_items"][0]["item"]["id"] == "prod_001"
    # 2 x 89.99 = 179.98 -> 17998 minor units on the line item.
    assert fetched["line_items"][0]["totals"][0]["amount"] == 17998


def test_in_memory_default_still_returns_same_object():
    store = InMemorySessionStore()
    s = {"id": "cs_x", "status": "incomplete"}
    store["cs_x"] = s
    store["cs_x"]["status"] = "ready_for_complete"   # in-place mutation
    assert store["cs_x"]["status"] == "ready_for_complete"
