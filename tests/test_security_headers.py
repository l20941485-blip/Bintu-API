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


def test_request_body_limit_rejects_declared_oversize_request():
    settings = Settings(max_request_body_bytes=1024)
    client = TestClient(create_app(settings))
    response = client.post(
        "/api/v1/rag/answers",
        content=b"x" * 1025,
        headers={"Content-Length": "1025"},
    )
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "request_too_large"


def test_api_docs_hidden_by_production_setting():
    client = TestClient(create_app(Settings(expose_api_docs=False)))
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404
