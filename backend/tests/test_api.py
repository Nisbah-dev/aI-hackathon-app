from fastapi.testclient import TestClient

from backend.app.analysis import allocate, assess
from backend.app.main import app

client = TestClient(app)


def test_score_missing_and_bounds():
    assert assess(None, 30)["priority"] is None
    assert assess(2, 30)["green_gap"] is None
    assert assess(1, 25, 0, 0, 0)["priority"] == 0
    assert assess(0, 45, 100, 100, 100)["priority"] == 100
    assert assess(0, 45)["heat_score"] == 100
    assert assess(0, 45)["environmental_need"] is None


def test_area_and_health():
    area = client.get("/api/area")
    assert area.status_code == 200
    assert area.json()["metadata"]["status"] == "OSM boundary · illustrative indicators"
    assert len(area.json()["blocks"]) == 18
    assert client.get("/health").status_code == 200


def test_budget_and_exclusivity():
    blocks = [{"id": "A", "area_ha": 1, "priority": 70}, {"id": "B", "area_ha": 2, "priority": 90}]
    result = allocate(blocks, 700000, ["Trees", "Permeable surface"])
    ids = [a["block_id"] for a in result["allocations"]]
    assert result["spent"] <= 700000
    assert len(ids) == len(set(ids))
    assert allocate(blocks, 0, ["Trees"])["spent"] == 0


def test_validation_and_report():
    assert client.post("/api/scenarios", json={"budget": -1, "types": ["Trees"]}).status_code == 422
    assert client.post("/api/scenarios", json={"budget": 100, "types": ["Unknown"]}).status_code == 422
    assert client.get("/api/blocks/missing").status_code == 404
    assert "Priority blocks" in client.get("/api/report").text


def test_copilot_template_is_structured(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    response = client.post("/api/copilot", json={"block_id": "B01-02"})
    assert response.status_code == 200
    assert response.json()["intervention"] in ("Trees", "Permeable surface", "Shade structures")
    assert response.json()["mode"] == "template"


def test_map_contains_basemaps_and_bridge():
    response = client.get("/api/map")
    assert response.status_code == 200
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert "World_Imagery" in response.text
    assert "World_Street_Map" in response.text
    assert "sitewise:select" in response.text
