import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import files as file_service


@pytest.fixture
def storage_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(file_service, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(app.state, "database_path", tmp_path / "db" / "localshare-test.sqlite3", raising=False)
    return tmp_path


@pytest.fixture
def client(storage_dir):
    with TestClient(app, client=("127.0.0.1", 50100)) as test_client:
        test_client.headers["Origin"] = "http://testserver"
        yield test_client


@pytest.fixture
def anonymous_client(storage_dir):
    with TestClient(app, client=("127.0.0.1", 50101)) as test_client:
        test_client.headers["Origin"] = "http://testserver"
        yield test_client
