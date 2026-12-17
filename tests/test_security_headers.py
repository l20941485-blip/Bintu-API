from fastapi.testclient import TestClient

from bintu.settings import Settings
from main import create_app


def test_security_headers_present_on_responses():
    client = TestClient(create_app(Settings()))
    for path in ("/openapi.json", "/does-not-exist"):
        response = client.get(path)
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert "max-age=31536000" in response.headers["strict-transport-security"]
        assert "camera=()" in response.headers["permissions-policy"]
