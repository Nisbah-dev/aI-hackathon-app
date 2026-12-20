"""Illustrative, reproducible planning scenarios. No engineering predictions."""

from math import cos, pi, sqrt

from shapely import affinity
from shapely.geometry import Point, shape
from shapely.ops import unary_union

EARTH_METRES = 6_371_008.8
ADDITIONAL = ("None", "Rain garden", "Permeable surface", "Rainwater harvesting", "Shade structures")

# Placeholder rates for early discussion only. Replace with local quotations.
WATER_OPTIONS = [
    {
        "name": "Rain garden",
        "unit": "m² installed",
        "cost_pkr": 6000,
        "note": "Requires soil infiltration and drainage assessment.",
    },
    {
        "name": "Permeable surface",
        "unit": "m² installed",
        "cost_pkr": 4500,
        "note": "Requires subgrade and maintenance assessment.",
    },
    {
        "name": "Rainwater harvesting",
        "unit": "m³ storage",
        "cost_pkr": 25000,
        "note": "Requires roof area, water quality and storage assessment.",
    },
]


def preview(block, settings):
    geometry = shape(block["geometry"])
    if geometry.is_empty or not geometry.is_valid:
        raise ValueError("The block geometry is invalid.")
    origin = geometry.centroid
    scale_y = EARTH_METRES * pi / 180
    scale_x = scale_y * cos(origin.y * pi / 180)
    if scale_x < 1:
        raise ValueError("This projection is unavailable at the poles.")
    local = affinity.scale(
        affinity.translate(geometry, -origin.x, -origin.y),
        xfact=scale_x,
        yfact=scale_y,
        origin=(0, 0),
    )
    area = local.area
    if area <= 0:
        raise ValueError("The block has no measurable area.")
    if settings.intervention_area_m2 > area:
        raise ValueError("Intervention area exceeds the block's projected area.")

    # A fixed grid makes the same scenario reproducible. Site suitability is unverified.
    radius = settings.canopy_radius_m
    step = max(2 * radius, sqrt(area / 6400))
    west, south, east, north = local.bounds
    nx = min(100, max(1, int((east - west) / step)))
    ny = min(100, max(1, int((north - south) / step)))
    points, circles = [], []
    for iy in range(ny):
        for ix in range(nx):
            if len(points) >= settings.tree_count:
                break
            point = Point(west + (ix + 0.5) * (east - west) / nx, south + (iy + 0.5) * (north - south) / ny)
            if local.contains(point):
                points.append([origin.y + point.y / scale_y, origin.x + point.x / scale_x])
                circles.append(point.buffer(radius, quad_segs=12).intersection(local))
        if len(points) >= settings.tree_count:
            break
    canopy = unary_union(circles).area if circles else 0
    rainfall_m = settings.rainfall_mm / 1000
    coefficients = {"Rain garden": 0.65, "Permeable surface": 0.5, "Rainwater harvesting": 0.8}
    managed = settings.intervention_area_m2 * rainfall_m * coefficients.get(settings.intervention, 0)
    daily = settings.population * settings.litres_per_person_day
    return {
        "block_id": block["id"],
        "baseline": {
            "heat_score": block["heat_score"],
            "green_gap": block["green_gap"],
            "water_constraint": block["water_constraint"],
            "environmental_pressure": block["environmental_pressure"],
            "feasibility": block["feasibility"],
            "environmental_need": block["environmental_need"],
            "priority": block["priority"],
            "ndvi": block["ndvi"],
            "lst_c": block["lst_c"],
        },
        "scenario": {
            "requested_trees": settings.tree_count,
            "placed_trees": len(points),
            "canopy_m2": round(canopy, 1),
            "additional_canopy_pct": round(100 * canopy / area, 2),
            "projected_area_m2": round(area, 1),
            "tree_points": points,
            "intervention": settings.intervention,
            "managed_rainwater_m3": round(managed, 2),
            "daily_demand_l": daily,
            "annual_demand_l": daily * 365,
            "source_daily_l": {
                key: round(daily * share / 100, 1) for key, share in settings.source_shares.items()
            },
        },
        "limitations": [
            "Canopy is additional theoretical circle area clipped to the block. Existing canopy and site constraints are unknown.",
            "Rainwater volume is an illustrative event estimate using fixed coefficients, not a hydrological model.",
            "Demand and source shares are user assumptions. Groundwater levels, quality and aquifer data are unavailable unless separately verified.",
            "No temperature reduction or engineering feasibility is inferred.",
        ],
    }
