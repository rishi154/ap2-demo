"""Pluggable persistence for ACP checkout sessions + Shared Payment Tokens.

In-memory is fine for a single-process demo, but a session created on one worker
is invisible to another (and lost on restart). SqliteSessionStore (stdlib sqlite3,
no extra deps) makes sessions/tokens durable and shareable across workers.
"""
from __future__ import annotations

import sqlite3
import threading
from typing import Optional, Protocol

from .types import CheckoutSession, SharedPaymentToken


class SessionStore(Protocol):
    def save_session(self, session: CheckoutSession) -> None: ...
    def get_session(self, session_id: str) -> Optional[CheckoutSession]: ...
    def save_token(self, token: SharedPaymentToken) -> None: ...
    def get_token(self, token_id: str) -> Optional[SharedPaymentToken]: ...


class InMemorySessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, CheckoutSession] = {}
        self._tokens: dict[str, SharedPaymentToken] = {}

    def save_session(self, session: CheckoutSession) -> None:
        self._sessions[session.id] = session

    def get_session(self, session_id: str) -> Optional[CheckoutSession]:
        return self._sessions.get(session_id)

    def save_token(self, token: SharedPaymentToken) -> None:
        self._tokens[token.id] = token

    def get_token(self, token_id: str) -> Optional[SharedPaymentToken]:
        return self._tokens.get(token_id)


class SqliteSessionStore:
    """Durable store backed by SQLite. Rows hold the model JSON."""

    def __init__(self, path: str) -> None:
        self._path = path
        self._lock = threading.Lock()
        with self._connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS acp_sessions (id TEXT PRIMARY KEY, data TEXT)")
            conn.execute("CREATE TABLE IF NOT EXISTS acp_tokens (id TEXT PRIMARY KEY, data TEXT)")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path)

    def _upsert(self, table: str, obj_id: str, data: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(f"INSERT OR REPLACE INTO {table} (id, data) VALUES (?, ?)", (obj_id, data))

    def _fetch(self, table: str, obj_id: str) -> Optional[str]:
        with self._lock, self._connect() as conn:
            row = conn.execute(f"SELECT data FROM {table} WHERE id = ?", (obj_id,)).fetchone()
        return row[0] if row else None

    def save_session(self, session: CheckoutSession) -> None:
        self._upsert("acp_sessions", session.id, session.model_dump_json())

    def get_session(self, session_id: str) -> Optional[CheckoutSession]:
        data = self._fetch("acp_sessions", session_id)
        return CheckoutSession.model_validate_json(data) if data else None

    def save_token(self, token: SharedPaymentToken) -> None:
        self._upsert("acp_tokens", token.id, token.model_dump_json())

    def get_token(self, token_id: str) -> Optional[SharedPaymentToken]:
        data = self._fetch("acp_tokens", token_id)
        return SharedPaymentToken.model_validate_json(data) if data else None
