from fastapi.testclient import TestClient

from backend.app.main import _login_attempts, app


def test_workspace_access_and_logout(monkeypatch):
    monkeypatch.setenv("SITEWISE_WORKSPACE_TOKEN", "test-only-workspace-secret")
    _login_attempts.clear()
    with TestClient(app) as client:
        assert client.get("/api/area").status_code == 401
        assert client.get("/api/map").status_code == 401
        assert client.post("/api/session", json={"token": "incorrect"}).status_code == 401
        assert (
            client.post(
                "/api/session",
                json={"token": "test-only-workspace-secret"},
                headers={"Origin": "https://untrusted.example"},
            ).status_code
            == 403
        )
        login = client.post("/api/session", json={"token": "test-only-workspace-secret"})
        assert login.status_code == 200
        assert "HttpOnly" in login.headers["set-cookie"]
        assert "SameSite=strict" in login.headers["set-cookie"]
        assert client.get("/api/area").status_code == 200
        assert client.get("/api/map").status_code == 200
        assert (
            client.post(
                "/api/scenarios",
                json={"budget": 0, "types": ["Trees"]},
                headers={"Origin": "https://untrusted.example"},
            ).status_code
            == 403
        )
        assert client.post("/api/session/logout").status_code == 200
        assert client.get("/api/area").status_code == 401
    _login_attempts.clear()
