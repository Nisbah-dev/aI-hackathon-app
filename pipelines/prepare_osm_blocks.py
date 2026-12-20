"""Create conceptual blocks from an OSM geocoded boundary or a local polygon."""

import argparse
import json
from pathlib import Path

import geopandas as gpd
import osmnx as ox
from shapely.geometry import box


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--place", default="E-11, Islamabad, Pakistan")
    parser.add_argument("--boundary", help="Optional local polygon file")
    parser.add_argument("--output", default="data/osm_blocks.geojson")
    parser.add_argument("--rows", type=int, default=5)
    parser.add_argument("--cols", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.rows <= 30 or not 1 <= args.cols <= 30:
        parser.error("Rows and columns must be between 1 and 30")
    boundary = gpd.read_file(args.boundary) if args.boundary else ox.geocode_to_gdf(args.place)
    boundary = boundary.to_crs(4326)
    if boundary.empty or not boundary.geom_type.isin(["Polygon", "MultiPolygon"]).all():
        raise ValueError("Boundary must contain polygons")
    projected = boundary.to_crs(boundary.estimate_utm_crs())
    geometry = projected.geometry.union_all()
    if not geometry.is_valid:
        raise ValueError("Boundary geometry is invalid")
    x1, y1, x2, y2 = geometry.bounds
    width, height = (x2 - x1) / args.cols, (y2 - y1) / args.rows
    records = []
    for row in range(args.rows):
        for col in range(args.cols):
            cell = box(x1 + col * width, y1 + row * height, x1 + (col + 1) * width, y1 + (row + 1) * height)
            clipped = cell.intersection(geometry)
            if clipped.is_empty or clipped.area < 100:
                continue
            if clipped.geom_type not in ("Polygon", "MultiPolygon"):
                continue
            records.append(
                {
                    "id": f"B{row + 1:02d}-{col + 1:02d}",
                    "area_ha": round(clipped.area / 10000, 3),
                    "ndvi": None,
                    "lst_c": None,
                    "geometry": clipped,
                }
            )
    if not records:
        raise ValueError("No polygon blocks were produced")
    gpd.GeoDataFrame(records, crs=projected.crs).to_crs(4326).to_file(args.output, driver="GeoJSON")
    output = Path(args.output)
    document = json.loads(output.read_text(encoding="utf-8"))
    document["name"] = args.place if not args.boundary else "Planning area"
    document["metadata"] = {
        "status": "Conceptual blocks",
        "source": "Local boundary" if args.boundary else "OpenStreetMap via Nominatim",
        "note": "Conceptual blocks clipped to the supplied boundary. Indicators are unavailable.",
    }
    output.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    print(
        f"Saved {len(records)} conceptual blocks to {args.output}. OSM boundaries are not cadastral boundaries."
    )


if __name__ == "__main__":
    main()
