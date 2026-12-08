def test_health_check(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "LocalShare"}


def test_empty_file_listing(client):
    response = client.get("/api/files")

    assert response.status_code == 200
    assert response.json() == {"files": []}
