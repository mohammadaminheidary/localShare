import sqlite3

from fastapi.testclient import TestClient

from app.core.security import token_hash
from app.main import app


def test_dashboard_and_local_api_work_without_login(client):
    page = client.get("/")
    assert page.status_code == 200
    assert 'id="app-shell" hidden' not in page.text
    assert 'id="app-shell"' in page.text
    assert 'id="login-form"' not in page.text
    assert 'type="password"' not in page.text

    assert client.get("/api/health").status_code == 200
    assert client.get("/api/files").json() == {"files": []}
    assert client.get("/api/devices").json() == {"devices": []}
    assert client.get("/api/network/info").status_code == 200
    assert client.post("/api/admin/login", json={"password": "unused"}).status_code == 404
    assert client.get("/api/admin/session").status_code == 404
    assert client.post("/api/admin/logout").status_code == 404


def test_local_dashboard_mutations_still_require_same_origin(client):
    headers = {"Origin": "https://attacker.example"}
    assert client.post(
        "/api/pairing/create",
        json={"host": "192.168.1.100", "port": 8765},
        headers=headers,
    ).status_code == 403
    assert client.post("/api/devices/" + "a" * 32 + "/revoke", headers=headers).status_code == 403


def test_remote_file_access_requires_valid_device_bearer(client, storage_dir):
    token = "T" * 43
    device_id = "a" * 32
    connection = sqlite3.connect(app.state.database_path)
    try:
        connection.execute(
            "INSERT INTO devices(device_id, name, platform, registered_at, token_hash) VALUES(?, ?, ?, ?, ?)",
            (device_id, "Test phone", "Android", 1.0, token_hash(token)),
        )
        connection.commit()
    finally:
        connection.close()

    with TestClient(app, client=("192.168.1.55", 50102)) as remote_client:
        assert remote_client.get("/api/files").status_code == 403
        assert remote_client.get("/api/files", headers={"Authorization": "Bearer invalid-token"}).status_code == 401
        authorized = remote_client.get("/api/files", headers={"Authorization": f"Bearer {token}"})
        assert authorized.status_code == 200
        uploaded = remote_client.post(
            "/api/files/upload",
            files={"file": ("from-device.txt", b"device payload")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert uploaded.status_code == 201
        assert remote_client.get(
            "/api/files/download/" + uploaded.json()["id"],
            headers={"Authorization": f"Bearer {token}"},
        ).content == b"device payload"
        assert remote_client.get("/api/devices", headers={"Authorization": f"Bearer {token}"}).status_code == 403


def test_pairing_and_device_admin_controls_are_loopback_only(storage_dir):
    with TestClient(app, client=("192.168.1.55", 50103)) as remote_client:
        assert remote_client.get("/api/network/info").status_code == 403
        assert remote_client.get("/api/pairing/requests").status_code == 403
        assert remote_client.get("/api/devices").status_code == 403
        assert remote_client.post(
            "/api/pairing/create",
            json={"host": "192.168.1.100", "port": 8765},
        ).status_code == 403
