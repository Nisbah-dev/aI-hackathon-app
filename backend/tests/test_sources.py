from fastapi.testclient import TestClient

from backend.app import sources
from backend.app.main import app

client = TestClient(app)


def test_import_updates_scores_and_map():
    before = client.get("/api/blocks/B01-02").json()
    response = client.post(
        "/api/sources/import",
        json={
            "name": "DHA survey",
            "format": "csv",
            "content": "id,ndvi,lst_c,water_constraint,environmental_pressure,feasibility\nB01-02,0.8,30,10,20,80",
        },
    )
    assert response.status_code == 200
    after = client.get("/api/blocks/B01-02").json()
    assert after["ndvi"] == 0.8 and after["priority"] != before["priority"]
    assert after["field_sources"]["ndvi"]["source"] == "DHA survey"
    assert client.get("/api/data-version").json()["revision"] != "0"
    assert "DHA survey" in str(client.get("/api/sources").json()["history"])
    assert client.get("/api/map").status_code == 200


def test_invalid_import_is_atomic():
    response = client.post(
        "/api/sources/import",
        json={"name": "Bad", "format": "csv", "content": "id,ndvi\nB01-02,0.5\nUNKNOWN,0.2"},
    )
    assert response.status_code == 422
    assert client.get("/api/data-version").json()["revision"] == "0"
    assert client.get("/api/sources").json()["history"] == []


def test_feed_sync_and_disconnect(monkeypatch):
    monkeypatch.setattr(sources, "fetch_feed", lambda url, secret: "id,water_constraint\nB01-02,91")
    response = client.post(
        "/api/sources/connect",
        json={
            "name": "Water feed",
            "url": "https://example.org/data.csv",
            "format": "csv",
            "interval_minutes": 5,
        },
    )
    assert response.status_code == 200
    ident = response.json()["id"]
    assert ident in sources.due_sources()
    assert client.post(f"/api/sources/{ident}/sync", json={}).status_code == 200
    assert client.get("/api/blocks/B01-02").json()["water_constraint"] == 91
    assert ident not in sources.due_sources()
    assert client.post(f"/api/sources/{ident}/disconnect", json={}).status_code == 200
    assert client.get("/api/sources").json()["sources"] == []
    assert client.get("/api/blocks/B01-02").json()["water_constraint"] == 91


def test_auth_and_private_feed_protection(monkeypatch):
    monkeypatch.setenv("SITEWISE_ADMIN_TOKEN", "test-admin")
    assert client.get("/api/sources").status_code == 401
    headers = {"X-SiteWise-Admin-Token": "test-admin"}
    assert client.get("/api/sources", headers=headers).status_code == 200
    monkeypatch.setattr(
        sources.socket, "getaddrinfo", lambda *args: [(None, None, None, None, ("127.0.0.1", 443))]
    )
    try:
        sources.fetch_feed("https://example.org/data")
    except ValueError as exc:
        assert "public" in str(exc)
    else:
        raise AssertionError("Private network fetch should be blocked")
