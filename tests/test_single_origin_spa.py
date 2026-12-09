from pathlib import Path

from fastapi.testclient import TestClient

import main


def test_single_origin_spa_and_reserved_routes(tmp_path, monkeypatch):
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "index.html").write_text("<!doctype html><html><title>Bintu</title></html>", encoding="utf-8")

    monkeypatch.setattr(main, "Path", lambda *args, **kwargs: Path(main.__file__))
    client = TestClient(main.create_app())

    health = client.get("/healthz")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    version = client.get("/version")
    assert version.status_code == 200

    missing_api = client.get("/api/v1/nonexistent-check")
    assert missing_api.status_code == 404
