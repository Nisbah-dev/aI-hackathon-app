"""Import a validated WGS84 FeatureCollection into PostGIS atomically."""

import argparse
import json
import os
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from .migrate import migrate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--area-id", default="default")
    args = parser.parse_args()
    data = json.loads(args.file.read_text(encoding="utf-8"))
    if data.get("type") != "FeatureCollection" or not data.get("features"):
        raise ValueError("Expected a nonempty FeatureCollection")
    ids = set()
    for f in data["features"]:
        p = f["properties"]
        ident = str(p["id"])
        if ident in ids or float(p["area_ha"]) <= 0:
            raise ValueError("Duplicate ID or invalid area")
        ids.add(ident)
        if p.get("ndvi") is not None and not -1 <= float(p["ndvi"]) <= 1:
            raise ValueError("NDVI outside valid range")
        if p.get("lst_c") is not None and not -80 <= float(p["lst_c"]) <= 100:
            raise ValueError("Temperature outside valid range")
        for key in ("water_constraint", "environmental_pressure", "feasibility"):
            if p.get(key) is not None and not 0 <= float(p[key]) <= 100:
                raise ValueError(f"{key} must be a score from 0 to 100 or null")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        migrate(conn)
        conn.execute("DELETE FROM study_areas WHERE id = %s", (args.area_id,))
        conn.execute(
            "INSERT INTO study_areas VALUES (%s,%s,%s)",
            (args.area_id, data.get("name", "Planning area"), Jsonb(data.get("metadata", {}))),
        )
        for f in data["features"]:
            conn.execute(
                "INSERT INTO planning_blocks VALUES (%s,%s,%s,ST_SetSRID(ST_GeomFromGeoJSON(%s),4326))",
                (args.area_id, str(f["properties"]["id"]), Jsonb(f["properties"]), json.dumps(f["geometry"])),
            )
    print(f"Imported {len(ids)} blocks.")


if __name__ == "__main__":
    main()
