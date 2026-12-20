from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.scenarios import preview

client = TestClient(app)


def test_preview_is_reproducible_and_bounded():
    request = {
        "block_id": "B01-02",
        "tree_count": 50,
        "canopy_radius_m": 3,
        "intervention": "Rain garden",
        "intervention_area_m2": 1000,
        "rainfall_mm": 25,
        "population": 1000,
        "litres_per_person_day": 120,
    }
    first = client.post("/api/scenarios/preview", json=request)
    assert first.status_code == 200
    assert first.json() == client.post("/api/scenarios/preview", json=request).json()
    result = first.json()["scenario"]
    assert 0 < result["additional_canopy_pct"] <= 100
    assert result["placed_trees"] <= 50
    assert len(result["tree_points"]) == result["placed_trees"]
    assert result["managed_rainwater_m3"] == 16.25
    assert result["daily_demand_l"] == 120000
    assert result["annual_demand_l"] == 43800000
    assert sum(result["source_daily_l"].values()) == 120000


def test_preview_rejects_invalid_inputs():
    for fields in (
        {"tree_count": 501},
        {"canopy_radius_m": 0},
        {"source_shares": {"Municipal": 100}},
        {"source_shares": {"Municipal": 80, "Groundwater": 30, "Tanker": 0}},
        {"intervention_area_m2": 1000000},
    ):
        assert client.post("/api/scenarios/preview", json={"block_id": "B01-02", **fields}).status_code == 422
    assert client.post("/api/scenarios/preview", json={"block_id": "missing"}).status_code == 404


def test_invalid_geometry_is_rejected():
    from types import SimpleNamespace

    import pytest

    block = {"geometry": {"type": "Polygon", "coordinates": []}}
    with pytest.raises(ValueError, match="geometry"):
        preview(block, SimpleNamespace())


def test_copilot_uses_validated_scenario(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    request = {
        "block_id": "B01-02",
        "question": "What is the water constraint?",
        "scenario": {"block_id": "B01-02", "tree_count": 10},
    }
    response = client.post("/api/copilot", json=request)
    assert response.status_code == 200
    assert "Water constraint" in response.json()["text"]
    assert "theoretical additional canopy" in response.json()["text"]
    request["scenario"]["block_id"] = "B01-03"
    assert client.post("/api/copilot", json=request).status_code == 422


def test_water_options_are_indicative():
    response = client.get("/api/scenarios/water-options")
    assert response.status_code == 200
    assert all(item["cost_pkr"] > 0 and item["unit"] for item in response.json())
