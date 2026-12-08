import json
import struct


def test_dashboard_and_assets_are_served(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "LocalShare" in page.text
    assert "/static/js/app.js" in page.text
    assert 'id="pwa-pairing-gate"' in page.text
    assert 'id="pairing-manual-pin"' in page.text

    script = client.get("/static/js/app.js")
    assert script.status_code == 200
    assert "initDashboard" in script.text

    for path in ("/static/js/auth.js", "/static/js/pairing.js"):
        module = client.get(path)
        assert module.status_code == 200
        assert "export" in module.text

    stylesheet = client.get("/static/css/app.css")
    assert stylesheet.status_code == 200
    assert "--canvas" in stylesheet.text
    assert ".pairing-pin-card strong" in stylesheet.text
    assert ".progress-track { height: 9px" in stylesheet.text
    assert '@font-face' in stylesheet.text
    assert 'font-family: "Vazirmatn"' in stylesheet.text

    assert 'href="/static/css/app.css"' in page.text
    assert "min-h-screen" not in page.text

    favicon = client.get("/static/assets/favicon.svg")
    assert favicon.status_code == 200

    font = client.get("/static/assets/fonts/Vazirmatn-Variable.woff2")
    assert font.status_code == 200
    assert font.content[:4] == b"wOF2"


def test_pwa_manifest_worker_and_icons_are_served(client):
    manifest_response = client.get("/manifest.webmanifest")
    assert manifest_response.status_code == 200
    assert manifest_response.headers["content-type"].startswith("application/manifest+json")
    manifest = json.loads(manifest_response.text)
    assert manifest["name"] == "LocalShare"
    assert manifest["start_url"] == "/"
    assert manifest["display"] == "standalone"
    assert any(icon["sizes"] == "192x192" for icon in manifest["icons"])
    assert any(icon["sizes"] == "512x512" for icon in manifest["icons"])

    worker = client.get("/sw.js")
    assert worker.status_code == 200
    assert worker.headers["service-worker-allowed"] == "/"
    assert "url.pathname.startsWith(\"/api/\")" in worker.text
    assert "/static/js/pairing.js" in worker.text

    for path, expected_size in (
        ("/static/assets/icons/localshare-192.png", 192),
        ("/static/assets/icons/localshare-512.png", 512),
        ("/static/assets/icons/localshare-maskable-512.png", 512),
    ):
        icon = client.get(path)
        assert icon.status_code == 200
        assert icon.content[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", icon.content[16:24]) == (expected_size, expected_size)
