"""Build a WGS84 block dataset from a polygon file and satellite observations.

Input features need an id column. Authenticate Earth Engine before running.
"""

import argparse
import json
from math import isfinite

import ee
import geopandas as gpd
from shapely.geometry import mapping


def main():
    p = argparse.ArgumentParser()
    p.add_argument("boundary", help="Polygon GeoJSON or other GeoPandas-readable file with id column")
    p.add_argument("output")
    p.add_argument("--project", required=True)
    p.add_argument("--start", required=True, help="Inclusive ISO date")
    p.add_argument("--end", required=True, help="Exclusive ISO date")
    p.add_argument("--name", default="Planning area")
    args = p.parse_args()
    zones = gpd.read_file(args.boundary).to_crs(4326)
    if "id" not in zones or zones.empty or zones["id"].astype(str).duplicated().any():
        raise ValueError("Provide nonempty polygons with unique id values")
    if not zones.geometry.is_valid.all() or not zones.geom_type.isin(["Polygon", "MultiPolygon"]).all():
        raise ValueError("All features must be valid polygons")
    areas = zones.to_crs(zones.estimate_utm_crs()).geometry.area / 10000
    ee.Initialize(project=args.project)

    def mask_s2(image):
        scl = image.select("SCL")
        mask = scl.neq(3).And(scl.neq(8)).And(scl.neq(9)).And(scl.neq(10)).And(scl.neq(11))
        return image.updateMask(mask).normalizedDifference(["B8", "B4"]).rename("ndvi")

    def mask_landsat(image):
        qa = image.select("QA_PIXEL")
        mask = qa.bitwiseAnd(63).eq(0).And(image.select("QA_RADSAT").eq(0))
        return (
            image.select("ST_B10")
            .multiply(0.00341802)
            .add(149)
            .subtract(273.15)
            .updateMask(mask)
            .rename("lst_c")
        )

    s2 = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterDate(args.start, args.end)
        .map(mask_s2)
        .median()
    )
    landsat = (
        ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
        .merge(ee.ImageCollection("LANDSAT/LC09/C02/T1_L2"))
        .filterDate(args.start, args.end)
        .filter(ee.Filter.eq("PROCESSING_LEVEL", "L2SP"))
        .map(mask_landsat)
        .median()
    )
    features = []
    for (_, zone), area in zip(zones.iterrows(), areas):
        geom = ee.Geometry(mapping(zone.geometry))
        # Separate reductions preserve the native scale of each observation.
        ndvi = s2.reduceRegion(ee.Reducer.mean(), geom, 10, maxPixels=1e8).get("ndvi").getInfo()
        lst = landsat.reduceRegion(ee.Reducer.mean(), geom, 30, maxPixels=1e8).get("lst_c").getInfo()
        supplemental = {}
        for key in ("water_constraint", "environmental_pressure", "feasibility"):
            value = zone.get(key)
            try:
                value = float(value)
                supplemental[key] = value if isfinite(value) and 0 <= value <= 100 else None
            except (TypeError, ValueError):
                supplemental[key] = None
        features.append(
            {
                "type": "Feature",
                "geometry": mapping(zone.geometry),
                "properties": {
                    "id": str(zone["id"]),
                    "area_ha": round(area, 3),
                    "ndvi": ndvi,
                    "lst_c": lst,
                    **supplemental,
                },
            }
        )
    result = {
        "type": "FeatureCollection",
        "name": args.name,
        "features": features,
        "metadata": {
            "status": "Satellite observations",
            "source": "Sentinel-2 SR Harmonized; Landsat 8/9 C2 L2",
            "period": f"{args.start} to {args.end} (end exclusive)",
            "note": "Cloud-masked median composites, then block means. Supplemental scores, if supplied, "
            "come from the input polygons and require local verification. Incomplete blocks remain unranked.",
        },
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, allow_nan=False)


if __name__ == "__main__":
    main()
