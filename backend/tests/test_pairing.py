import base64
import json
import re
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import pairing as pairing_service
from app.core.security import token_hash


PAIRING_TOKEN = "Q" * 43
POLL_TOKEN = "R" * 43
DEVICE_TOKEN = "S" * 43


def _create_pairing_with_known_token(client, monkeypatch):
    captured = {}
    real_make = pairing_service.qrcode.make

    def capture_qr(payload, *args, **kwargs):
        captured["payload"] = json.loads(payload)
        return real_make(payload, *args, **kwargs)

    tokens = iter([PAIRING_TOKEN, POLL_TOKEN, DEVICE_TOKEN])
    monkeypatch.setattr(pairing_service, "new_token", lambda: next(tokens))
    monkeypatch.setattr(pairing_service.qrcode, "make", capture_qr)
    response = client.post(
        "/api/pairing/create",
        json={"host": "192.168.1.100", "port": 8765},
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert re.fullmatch(r"\d{4}", response.json()["manual_code"])
    return response.json(), captured["payload"]


def test_qr_pairing_requires_approval_and_issues_hashed_token_once(client, monkeypatch, storage_dir):
    created, qr_payload = _create_pairing_with_known_token(client, monkeypatch)
    assert created["qr_code"].startswith("data:image/png;base64,")
    assert "token" not in created
    assert json.loads(created["pairing_data"]) == qr_payload
    assert qr_payload == {
        "service": "LocalShare", "version": 1, "host": "192.168.1.100", "port": 8765,
        "session_id": created["session_id"], "token": PAIRING_TOKEN,
    }
    image = base64.b64decode(created["qr_code"].split(",", 1)[1])
    assert image.startswith(b"\x89PNG\r\n\x1a\n")
    connection = sqlite3.connect(client.app.state.database_path)
    try:
        assert connection.execute("SELECT token_hash FROM pairing_sessions WHERE session_id = ?", (created["session_id"],)).fetchone()[0] == token_hash(PAIRING_TOKEN)
    finally:
        connection.close()

    request = client.post(
        "/api/pairing/request",
        json={"session_id": created["session_id"], "token": PAIRING_TOKEN, "device_name": "Test phone", "platform": "Android"},
    )
    assert request.status_code == 202
    assert request.headers["cache-control"] == "no-store"
    request_data = request.json()
    assert request_data["status"] == "pending"
    connection = sqlite3.connect(client.app.state.database_path)
    try:
        assert connection.execute("SELECT token_hash FROM pairing_sessions WHERE session_id = ?", (created["session_id"],)).fetchone()[0] is None
    finally:
        connection.close()

    # The temporary QR credential is consumed at the first valid pairing request.
    reused = client.post(
        "/api/pairing/request",
        json={"session_id": created["session_id"], "token": PAIRING_TOKEN, "device_name": "Replay", "platform": "Android"},
    )
    assert reused.status_code == 409
    pending = client.get("/api/pairing/requests")
    assert pending.json()["requests"][0]["device_name"] == "Test phone"

    request_id = request_data["request_id"]
    pending_status = client.get(
        f"/api/pairing/requests/{request_id}/status",
        headers={"Authorization": f"Bearer {POLL_TOKEN}"},
    )
    assert pending_status.json() == {"status": "pending"}
    assert client.post(f"/api/pairing/requests/{request_id}/approve", headers={"Origin": "http://testserver"}).json()["status"] == "approved"

    completed = client.get(
        f"/api/pairing/requests/{request_id}/status",
        headers={"Authorization": f"Bearer {POLL_TOKEN}"},
    )
    assert completed.headers["cache-control"] == "no-store"
    assert completed.json() == {"status": "approved", "device_id": completed.json()["device_id"], "access_token": DEVICE_TOKEN}
    device_id = completed.json()["device_id"]
    assert client.get("/api/files", headers={"Authorization": f"Bearer {DEVICE_TOKEN}"}).status_code == 200
    assert client.get("/api/devices", headers={"Authorization": f"Bearer {DEVICE_TOKEN}"}).status_code == 403
    with TestClient(app, client=("192.168.1.25", 50105)) as restarted:
        assert restarted.get("/api/files", headers={"Authorization": f"Bearer {DEVICE_TOKEN}"}).status_code == 200

    # Permanent tokens are returned only to the polling client and only once.
    assert client.get(
        f"/api/pairing/requests/{request_id}/status",
        headers={"Authorization": f"Bearer {POLL_TOKEN}"},
    ).status_code == 401

    devices = client.get("/api/devices").json()["devices"]
    assert len(devices) == 1
    assert devices[0]["device_id"] == device_id
    assert devices[0]["name"] == "Test phone"
    assert devices[0]["status"] == "active"

    connection = sqlite3.connect(app_path := client.app.state.database_path)
    try:
        stored_hash = connection.execute("SELECT token_hash FROM devices WHERE device_id = ?", (device_id,)).fetchone()[0]
        assert stored_hash == token_hash(DEVICE_TOKEN)
        with open(app_path, "rb") as database_file:
            assert DEVICE_TOKEN.encode() not in database_file.read()
    finally:
        connection.close()

    renamed = client.post(
        f"/api/devices/{device_id}/rename",
        json={"name": "Office phone"},
        headers={"Origin": "http://testserver"},
    )
    assert renamed.json()["name"] == "Office phone"
    revoked = client.post(f"/api/devices/{device_id}/revoke", headers={"Origin": "http://testserver"})
    assert revoked.json()["status"] == "revoked"
    assert client.get("/api/files", headers={"Authorization": f"Bearer {DEVICE_TOKEN}"}).status_code == 401


def test_invalid_pairing_token_does_not_consume_valid_token(client, monkeypatch):
    created, _ = _create_pairing_with_known_token(client, monkeypatch)
    invalid = client.post(
        "/api/pairing/request",
        json={"session_id": created["session_id"], "token": "X" * 43, "device_name": "Phone", "platform": "Android"},
    )
    assert invalid.status_code == 401
    valid = client.post(
        "/api/pairing/request",
        json={"session_id": created["session_id"], "token": PAIRING_TOKEN, "device_name": "Phone", "platform": "Android"},
    )
    assert valid.status_code == 202


def test_four_digit_pin_connects_immediately_and_issues_device_token_once(client, monkeypatch, storage_dir):
    created, _ = _create_pairing_with_known_token(client, monkeypatch)
    code = created["manual_code"]
    database = client.app.state.database_path
    connection = sqlite3.connect(database)
    try:
        assert connection.execute("SELECT manual_code_hash FROM pairing_sessions WHERE session_id = ?", (created["session_id"],)).fetchone()[0] == token_hash(code)
        with open(database, "rb") as database_file:
            assert code.encode() not in database_file.read()
    finally:
        connection.close()
    request = client.post(
        "/api/pairing/request",
        json={"pin": code, "device_name": "Android browser", "platform": "Android PWA"},
    )
    assert request.status_code == 200
    assert request.headers["cache-control"] == "no-store"
    connected = request.json()
    assert connected["status"] == "approved"
    assert re.fullmatch(r"[0-9a-f]{32}", connected["device_id"])
    connection = sqlite3.connect(database)
    try:
        assert connection.execute("SELECT manual_code_hash FROM pairing_sessions WHERE session_id = ?", (created["session_id"],)).fetchone()[0] is None
    finally:
        connection.close()
    assert client.get("/api/pairing/requests").json()["requests"] == []
    assert client.get("/api/devices").json()["devices"][0]["device_id"] == connected["device_id"]

    # The PIN is single-use; replay cannot issue a second device credential.
    replay = client.post(
        "/api/pairing/request",
        json={"pin": code, "device_name": "Replay", "platform": "Android PWA"},
    )
    assert replay.status_code == 401
    assert client.post(
        "/api/files/upload",
        files={"file": ("unauthorized.txt", b"no token")},
        headers={"Authorization": "Bearer " + "X" * 43},
    ).status_code == 401

    assert client.get("/api/files", headers={"Authorization": f"Bearer {connected['access_token']}"}).status_code == 200
    assert client.get("/api/devices", headers={"Authorization": f"Bearer {connected['access_token']}"}).status_code == 403


def test_pairing_pin_attempts_are_rate_limited(anonymous_client):
    body = {"pin": "0000", "device_name": "Phone", "platform": "Android PWA"}
    for _ in range(3):
        assert anonymous_client.post("/api/pairing/request", json=body).status_code == 401
    assert anonymous_client.post("/api/pairing/request", json=body).status_code == 429


def test_expired_pairing_pin_cannot_create_a_request(storage_dir, monkeypatch):
    now = time.time()
    from app.services.database import initialize_database

    class Clock:
        value = now

        @classmethod
        def time(cls):
            return cls.value

    monkeypatch.setattr(pairing_service, "time", Clock)
    monkeypatch.setattr(pairing_service, "new_token", lambda: PAIRING_TOKEN)
    app_path = storage_dir / "expired-pin.sqlite3"
    initialize_database(app_path)
    created = pairing_service.create_pairing(app_path, "192.168.1.100", 8765)
    Clock.value = now + 121
    with pytest.raises(ValueError, match="PAIRING_EXPIRED"):
        pairing_service.accept_pairing_request(
            app_path, None, None, "Phone", "Android PWA", "192.168.1.2", manual_code=created["manual_code"]
        )


def test_pairing_request_rate_limit(anonymous_client):
    body = {"session_id": "0" * 32, "token": "X" * 43, "device_name": "Phone", "platform": "Android"}
    for _ in range(5):
        assert anonymous_client.post("/api/pairing/request", json=body).status_code == 409
    assert anonymous_client.post("/api/pairing/request", json=body).status_code == 429


def test_rejected_pairing_never_issues_device_token(client, monkeypatch):
    created, _ = _create_pairing_with_known_token(client, monkeypatch)
    requested = client.post(
        "/api/pairing/request",
        json={"session_id": created["session_id"], "token": PAIRING_TOKEN, "device_name": "Guest phone", "platform": "Android"},
    ).json()
    request_id = requested["request_id"]
    rejected = client.post(f"/api/pairing/requests/{request_id}/reject", headers={"Origin": "http://testserver"})
    assert rejected.json()["status"] == "rejected"
    status = client.get(f"/api/pairing/requests/{request_id}/status", headers={"Authorization": f"Bearer {POLL_TOKEN}"})
    assert status.json() == {"status": "rejected"}
    assert client.get("/api/devices").json()["devices"] == []


def test_pairing_token_expiration(storage_dir, monkeypatch):
    now = time.time()
    from app.services.database import initialize_database

    class Clock:
        value = now

        @classmethod
        def time(cls):
            return cls.value

    monkeypatch.setattr(pairing_service, "time", Clock)
    monkeypatch.setattr(pairing_service, "new_token", lambda: PAIRING_TOKEN)
    app_path = storage_dir / "pairing.sqlite3"
    initialize_database(app_path)
    created = pairing_service.create_pairing(app_path, "192.168.1.100", 8765)
    monkeypatch.setattr(pairing_service, "time", Clock)
    Clock.value = now + 121
    with pytest.raises(ValueError, match="PAIRING_EXPIRED"):
        pairing_service.accept_pairing_request(app_path, created["session_id"], PAIRING_TOKEN, "Phone", "Android", "127.0.0.1")
