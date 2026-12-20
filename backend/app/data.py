"""Load validated GeoJSON. The bundled dataset is explicitly illustrative."""

import json
import os
from math import isfinite
from pathlib import Path

from .analysis import assess

ROOT = Path(__file__).resolve().parents[2]


def load_dataset():
    if os.getenv("DATABASE_URL"):
        import psycopg

        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            row = conn.execute(
                "SELECT name, metadata FROM study_areas WHERE id = %s",
                (os.getenv("STUDY_AREA_ID", "default"),),
            ).fetchone()
            if not row:
                raise ValueError("Study area has not been imported")
            features = conn.execute(
                "SELECT id, properties, ST_AsGeoJSON(geom) FROM planning_blocks "
                "WHERE area_id = %s ORDER BY id",
                (os.getenv("STUDY_AREA_ID", "default"),),
            ).fetchall()
        data = {
            "type": "FeatureCollection",
            "name": row[0],
            "metadata": row[1],
            "features": [
                {"type": "Feature", "properties": p, "geometry": json.loads(g)} for _, p, g in features
            ],
        }
    else:
        path = Path(os.environ.get("SITEWISE_DATA", ROOT / "data" / "demo.geojson"))
        data = json.loads(path.read_text(encoding="utf-8"))
    from .sources import overlay

    data = overlay(data)
    if data.get("type") != "FeatureCollection":
        raise ValueError("Dataset must be a GeoJSON FeatureCollection")
    blocks = []
    seen = set()
    for feature in data["features"]:
        p = feature["properties"]
        ident = str(p["id"])
        area = float(p["area_ha"])
        if not ident or ident in seen or not isfinite(area) or area <= 0:
            raise ValueError("Block IDs must be unique and areas positive")
        if feature.get("geometry", {}).get("type") not in ("Polygon", "MultiPolygon"):
            raise ValueError("Block geometry must be a polygon or multipolygon")
        seen.add(ident)
        ndvi, lst = p.get("ndvi"), p.get("lst_c")
        if ndvi is not None and (not isinstance(ndvi, (int, float)) or not -1 <= ndvi <= 1):
            raise ValueError("NDVI outside valid range")
        if lst is not None and (not isinstance(lst, (int, float)) or not -80 <= lst <= 100):
            raise ValueError("Temperature outside valid range")
        for key in ("water_constraint", "environmental_pressure", "feasibility"):
            value = p.get(key)
            if value is not None and (not isinstance(value, (int, float)) or not 0 <= value <= 100):
                raise ValueError(f"{key} must be a score from 0 to 100 or null")
        block = {
            "id": ident,
            "area_ha": area,
            "ndvi": ndvi,
            "lst_c": lst,
            "geometry": feature["geometry"],
            "field_sources": p.get("_field_sources", {}),
            **assess(
                ndvi, lst, p.get("water_constraint"), p.get("environmental_pressure"), p.get("feasibility")
            ),
        }
        blocks.append(block)
    if not blocks:
        raise ValueError("Dataset is empty")
    ranks = {
        value: 1 + sum(b["priority"] is not None and b["priority"] > value for b in blocks)
        for value in {b["priority"] for b in blocks if b["priority"] is not None}
    }
    for block in blocks:
        block["rank"] = ranks.get(block["priority"])
    return {"name": data.get("name", "Planning area"), "metadata": data.get("metadata", {}), "blocks": blocks}
