from fastapi.testclient import TestClient

from backend.app.main import app


def test_vercel_requires_persistent_source_storage(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("SITEWISE_ADMIN_TOKEN", "admin")
    client = TestClient(app)
    assert client.get("/api/area").status_code == 200
    response = client.get("/api/sources", headers={"X-SiteWise-Admin-Token": "admin"})
    assert response.status_code == 503


def test_scheduler_requires_secret_even_with_workspace_protection(monkeypatch):
    monkeypatch.setenv("SITEWISE_WORKSPACE_TOKEN", "workspace")
    monkeypatch.setenv("SITEWISE_CRON_SECRET", "scheduler")
    client = TestClient(app)
    assert client.post("/api/cron/sync").status_code == 401
    response = client.post("/api/cron/sync", headers={"Authorization": "Bearer scheduler"})
    assert response.status_code == 200
    assert response.json() == {"results": []}
