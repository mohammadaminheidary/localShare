"""SQLite persistence for LocalShare credentials, devices, and pairing state."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS pairing_sessions (
    session_id TEXT PRIMARY KEY,
    token_hash TEXT,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    state TEXT NOT NULL,
    request_id TEXT UNIQUE,
    request_token_hash TEXT,
    request_expires_at REAL,
    manual_code_hash TEXT,
    device_name TEXT,
    platform TEXT,
    client_ip TEXT,
    approved_at REAL,
    device_id TEXT
);
CREATE TABLE IF NOT EXISTS devices (
    device_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    platform TEXT NOT NULL,
    registered_at REAL NOT NULL,
    last_active REAL,
    token_hash TEXT NOT NULL UNIQUE,
    revoked_at REAL
);
CREATE TABLE IF NOT EXISTS rate_limit_events (
    action TEXT NOT NULL,
    client_key TEXT NOT NULL,
    occurred_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_pairing_state ON pairing_sessions(state, expires_at);
CREATE INDEX IF NOT EXISTS ix_devices_active ON devices(revoked_at, registered_at);
CREATE INDEX IF NOT EXISTS ix_rate_limit_window ON rate_limit_events(action, client_key, occurred_at);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=10, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def initialize_database(path: str | Path) -> None:
    db_path = Path(path)
    connection = connect(db_path)
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(SCHEMA)
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(pairing_sessions)")}
        if "manual_code_hash" not in columns:
            connection.execute("ALTER TABLE pairing_sessions ADD COLUMN manual_code_hash TEXT")
        connection.execute("CREATE INDEX IF NOT EXISTS ix_pairing_manual_code ON pairing_sessions(manual_code_hash, state, expires_at)")
        # Retire legacy administrator credentials without touching pairing/device data.
        connection.execute("DROP TABLE IF EXISTS admin_sessions")
        connection.execute("DROP TABLE IF EXISTS admin_credentials")
        connection.execute("DELETE FROM rate_limit_events WHERE action = 'admin-login'")
        if os.name != "nt":
            os.chmod(db_path, 0o600)
    finally:
        connection.close()


def iso_time(timestamp: float | None) -> str | None:
    if timestamp is None:
        return None
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()
