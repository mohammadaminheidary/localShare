def test_download_preserves_name_and_contents(client):
    body = b"download payload\x00"
    uploaded = client.post("/api/files/upload", files={"file": ("archive.bin", body)}).json()

    response = client.get(f"/api/files/download/{uploaded['id']}")

    assert response.status_code == 200
    assert response.content == body
    assert "archive.bin" in response.headers["content-disposition"]


def test_download_unknown_id_returns_404(client):
    response = client.get("/api/files/download/00000000000000000000000000000000")

    assert response.status_code == 404
