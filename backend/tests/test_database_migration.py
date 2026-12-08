import sqlite3

from app.services.database import initialize_database


def test_legacy_admin_tables_are_removed_and_pairing_data_is_preserved(tmp_path):
    path = tmp_path / "existing.sqlite3"
    initialize_database(path)
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE admin_credentials (id INTEGER PRIMARY KEY, salt BLOB, password_hash BLOB, created_at REAL);
            CREATE TABLE admin_sessions (token_hash TEXT PRIMARY KEY, created_at REAL, expires_at REAL);
            INSERT INTO admin_credentials VALUES (1, X'00', X'00', 1.0);
            INSERT INTO admin_sessions VALUES ('legacy-session-hash', 1.0, 2.0);
            INSERT INTO pairing_sessions(session_id, created_at, expires_at, state, device_name, platform)
                VALUES ('bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb', 1.0, 9999999999.0, 'pending', 'Phone', 'Android');
            INSERT INTO devices(device_id, name, platform, registered_at, token_hash)
                VALUES ('aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'Paired phone', 'Android', 1.0, 'preserved-device-hash');
            INSERT INTO rate_limit_events VALUES ('admin-login', '127.0.0.1', 1.0);
            INSERT INTO rate_limit_events VALUES ('pairing-request', '192.168.1.2', 1.0);
            """
        )
        connection.commit()
    finally:
        connection.close()

    initialize_database(path)

    connection = sqlite3.connect(path)
    try:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "admin_credentials" not in tables
        assert "admin_sessions" not in tables
        assert connection.execute("SELECT state FROM pairing_sessions WHERE session_id = ?", ("b" * 32,)).fetchone()[0] == "pending"
        assert connection.execute("SELECT token_hash FROM devices WHERE device_id = ?", ("a" * 32,)).fetchone()[0] == "preserved-device-hash"
        assert connection.execute("SELECT COUNT(*) FROM rate_limit_events WHERE action = 'admin-login'").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM rate_limit_events WHERE action = 'pairing-request'").fetchone()[0] == 1
    finally:
        connection.close()


def test_existing_pairing_table_gets_pin_hash_column_without_data_loss(tmp_path):
    path = tmp_path / "pre-pin.sqlite3"
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            """CREATE TABLE pairing_sessions (
                session_id TEXT PRIMARY KEY, token_hash TEXT, created_at REAL NOT NULL,
                expires_at REAL NOT NULL, state TEXT NOT NULL, request_id TEXT UNIQUE,
                request_token_hash TEXT, request_expires_at REAL, device_name TEXT,
                platform TEXT, client_ip TEXT, approved_at REAL, device_id TEXT
            )"""
        )
        connection.execute(
            "INSERT INTO pairing_sessions(session_id, created_at, expires_at, state, device_name) VALUES(?, ?, ?, ?, ?)",
            ("c" * 32, 10.0, 1000.0, "pending", "Existing phone"),
        )
        connection.commit()
    finally:
        connection.close()

    initialize_database(path)

    connection = sqlite3.connect(path)
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(pairing_sessions)")}
        assert "manual_code_hash" in columns
        row = connection.execute("SELECT state, device_name FROM pairing_sessions WHERE session_id = ?", ("c" * 32,)).fetchone()
        assert row == ("pending", "Existing phone")
    finally:
        connection.close()
