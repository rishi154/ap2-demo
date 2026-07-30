"""Dict-compatible persistence for UCP checkout sessions.

The REST route and the A2A binding run as separate processes; with an in-memory dict
a session created over one transport (or on one worker) is invisible to the other.
SqliteSessionStore (stdlib, no deps) makes UCP sessions shared + durable when
UCP_DB_PATH is set.

Both backends implement the mapping subset the session code uses (`in`, `[]` get/set),
so `checkout_sessions` stays a drop-in. NOTE: with the SQLite backend, callers that
mutate a session in place must write it back (`checkout_sessions[id] = session`) — the
session handlers do this after each mutation. For the in-memory backend the writeback
is a harmless re-set of the same object.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading


class InMemorySessionStore:
    def __init__(self) -> None:
        self._d: dict[str, dict] = {}

    def __contains__(self, key: str) -> bool:
        return key in self._d

    def __getitem__(self, key: str) -> dict:
        return self._d[key]

    def __setitem__(self, key: str, value: dict) -> None:
        self._d[key] = value


class SqliteSessionStore:
    def __init__(self, path: str, table: str = "ucp_sessions") -> None:
        self._path = path
        self._table = table
        self._lock = threading.Lock()
        with self._connect() as conn:
            conn.execute(f"CREATE TABLE IF NOT EXISTS {table} (id TEXT PRIMARY KEY, data TEXT)")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path)

    def __contains__(self, key: str) -> bool:
        with self._lock, self._connect() as conn:
            return conn.execute(
                f"SELECT 1 FROM {self._table} WHERE id = ?", (key,)
            ).fetchone() is not None

    def __getitem__(self, key: str) -> dict:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                f"SELECT data FROM {self._table} WHERE id = ?", (key,)
            ).fetchone()
        if row is None:
            raise KeyError(key)
        return json.loads(row[0])

    def __setitem__(self, key: str, value: dict) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                f"INSERT OR REPLACE INTO {self._table} (id, data) VALUES (?, ?)",
                (key, json.dumps(value, default=str)),
            )


def make_session_store():
    """Durable SQLite store when UCP_DB_PATH is set; in-memory otherwise."""
    path = os.getenv("UCP_DB_PATH")
    return SqliteSessionStore(path) if path else InMemorySessionStore()
