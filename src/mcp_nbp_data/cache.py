"""A simple SQLite cache for HTTP responses (key = URL path, value = JSON)."""

import json
import sqlite3
import time
from pathlib import Path
from typing import Any


class Cache:
    def __init__(self, path: str | Path = "cache.db", ttl_seconds: int = 3600) -> None:
        self.ttl = ttl_seconds
        self.conn = sqlite3.connect(path)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS cache ("
            " key TEXT PRIMARY KEY, value TEXT NOT NULL, saved_at REAL NOT NULL)"
        )

    def get(self, key: str) -> Any | None:
        row = self.conn.execute(
            "SELECT value, saved_at FROM cache WHERE key = ?", (key,)
        ).fetchone()
        if row is None:
            return None
        value, saved_at = row
        if time.time() - saved_at > self.ttl:
            return None  # entry has expired
        return json.loads(value)

    def set(self, key: str, value: Any) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO cache (key, value, saved_at) VALUES (?, ?, ?)",
            (key, json.dumps(value), time.time()),
        )
        self.conn.commit()
