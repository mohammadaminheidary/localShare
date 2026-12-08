"""Small persistent sliding-window limiter for pairing routes."""

from __future__ import annotations

from pathlib import Path
import sqlite3
import time

from app.services.database import connect


def allow(path: str | Path, action: str, client_key: str, limit: int, window_seconds: int) -> bool:
    now = time.time()
    connection = connect(path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("DELETE FROM rate_limit_events WHERE occurred_at < ?", (now - 86400,))
        recent = connection.execute(
            "SELECT COUNT(*) AS count FROM rate_limit_events WHERE action = ? AND client_key = ? AND occurred_at > ?",
            (action, client_key, now - window_seconds),
        ).fetchone()["count"]
        if recent >= limit:
            connection.commit()
            return False
        connection.execute(
            "INSERT INTO rate_limit_events(action, client_key, occurred_at) VALUES(?, ?, ?)",
            (action, client_key, now),
        )
        connection.commit()
        return True
    except sqlite3.Error:
        connection.rollback()
        return False
    finally:
        connection.close()
