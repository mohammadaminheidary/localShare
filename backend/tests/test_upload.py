import asyncio

import pytest

from app.config import CHUNK_SIZE
from app.services import files as file_service


def test_upload_and_list_file(client):
    response = client.post("/api/files/upload", files={"file": ("notes.txt", b"hello")})

    assert response.status_code == 201
    uploaded = response.json()
    assert uploaded["name"] == "notes.txt"
    assert uploaded["size"] == 5

    listing = client.get("/api/files").json()["files"]
    assert listing == [uploaded]


def test_duplicate_names_get_unique_ids_and_do_not_overwrite(client):
    first = client.post("/api/files/upload", files={"file": ("same.txt", b"first")}).json()
    second = client.post("/api/files/upload", files={"file": ("same.txt", b"second")}).json()

    assert first["id"] != second["id"]
    assert {item["id"] for item in client.get("/api/files").json()["files"]} == {first["id"], second["id"]}
    assert client.get(f"/api/files/download/{first['id']}").content == b"first"
    assert client.get(f"/api/files/download/{second['id']}").content == b"second"


@pytest.mark.parametrize(
    ("submitted", "expected"),
    [("../private.txt", "private.txt"), (r"C:\\temp\\report.txt", "report.txt"), (" . ", "upload")],
)
def test_upload_filename_is_reduced_to_safe_basename(client, submitted, expected):
    response = client.post("/api/files/upload", files={"file": (submitted, b"data")})

    assert response.status_code == 201
    assert response.json()["name"] == expected


def test_upload_limit_returns_413_and_removes_partial_file(client, storage_dir, monkeypatch):
    monkeypatch.setattr(file_service, "MAX_UPLOAD_BYTES", 5)

    response = client.post("/api/files/upload", files={"file": ("oversize.bin", b"123456")})

    assert response.status_code == 413
    assert list(storage_dir.glob("*.json")) == []
    assert list(storage_dir.glob("*oversize*")) == []


def test_default_upload_limit_is_10_gibibytes():
    from app import config

    assert config.MAX_UPLOAD_BYTES == 10 * 1024**3


def test_upload_reads_are_bounded_and_failed_upload_is_cleaned(storage_dir, monkeypatch):
    monkeypatch.setattr(file_service, "MAX_UPLOAD_BYTES", 10 * CHUNK_SIZE)

    class ChunkedUpload:
        filename = "chunked.dat"

        def __init__(self):
            self.calls = []
            self.remaining = 2 * CHUNK_SIZE + 17

        async def read(self, size):
            self.calls.append(size)
            count = min(size, self.remaining)
            self.remaining -= count
            return b"x" * count

        async def close(self):
            pass

    upload = ChunkedUpload()
    record = asyncio.run(file_service.save_upload(upload))
    assert record["size"] == 2 * CHUNK_SIZE + 17
    assert upload.calls and max(upload.calls) <= CHUNK_SIZE

    class BrokenUpload(ChunkedUpload):
        async def read(self, size):
            self.calls.append(size)
            if len(self.calls) == 1:
                return b"partial"
            raise OSError("simulated interrupted read")

    with pytest.raises(OSError, match="simulated interrupted read"):
        asyncio.run(file_service.save_upload(BrokenUpload()))
    assert len(list(storage_dir.glob("*.json"))) == 1
    assert len(list(storage_dir.glob("*.dat"))) == 1


def test_interrupted_upload_leaves_no_partial_artifact(storage_dir):
    class InterruptedUpload:
        filename = "interrupted.dat"

        async def read(self, size):
            raise asyncio.CancelledError()

        async def close(self):
            pass

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(file_service.save_upload(InterruptedUpload()))
    assert list(storage_dir.iterdir()) == []
