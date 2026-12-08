import json


def test_path_traversal_ids_are_rejected(client):
    for file_id in ("../secrets", "%2e%2e%2fsecrets", "a" * 31 + "!"):
        response = client.get(f"/api/files/download/{file_id}")
        assert response.status_code in (404, 422)


def test_malformed_metadata_and_incomplete_upload_files_are_ignored(client, storage_dir):
    (storage_dir / "unfinished.txt").write_bytes(b"partial")
    (storage_dir / "invalid.json").write_text("not-json", encoding="utf-8")
    (storage_dir / f"{'a' * 32}.json").write_text(
        json.dumps({"id": "a" * 32, "name": "escape.txt", "suffix": "/../../outside"}),
        encoding="utf-8",
    )

    response = client.get("/api/files")

    assert response.status_code == 200
    assert response.json() == {"files": []}
    assert client.get(f"/api/files/download/{'a' * 32}").status_code == 404


def test_listing_ignores_content_without_metadata(client, storage_dir):
    (storage_dir / f"{'b' * 32}.txt").write_bytes(b"orphan")

    assert client.get("/api/files").json() == {"files": []}
