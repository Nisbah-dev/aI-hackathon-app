"""Transparent screening and budget allocation for planning scenarios."""

from math import isfinite

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

# Planning assumptions, in PKR. Validate against local quotes before use.
INTERVENTIONS = {
    "Trees": {"unit_cost": 18000, "units_per_ha": 12, "effect": 1.0},
    "Permeable surface": {"unit_cost": 4500, "units_per_ha": 35, "effect": 0.8},
    "Shade structures": {"unit_cost": 65000, "units_per_ha": 3, "effect": 0.9},
}


def assess(ndvi, lst, water=None, pressure=None, feasibility=None):
    """PRD screening scores. Missing inputs remain unavailable."""

    def valid(value, low, high):
        return isinstance(value, (int, float)) and isfinite(value) and low <= value <= high

    heat = round(max(0, min(100, (lst - 25) * 5)), 1) if valid(lst, -80, 100) else None
    gap = round(max(0, min(100, (1 - ndvi) * 100)), 1) if valid(ndvi, -1, 1) else None
    water = water if valid(water, 0, 100) else None
    pressure = pressure if valid(pressure, 0, 100) else None
    feasibility = feasibility if valid(feasibility, 0, 100) else None
    need = (
        None
        if any(v is None for v in (heat, gap, water, pressure))
        else round(0.3 * heat + 0.3 * gap + 0.2 * water + 0.2 * pressure, 1)
    )
    priority = None if need is None or feasibility is None else round(0.75 * need + 0.25 * feasibility, 1)
    return {
        "heat_score": heat,
        "green_gap": gap,
        "water_constraint": water,
        "environmental_pressure": pressure,
        "feasibility": feasibility,
        "environmental_need": need,
        "priority": priority,
    }


def allocate(blocks, budget, types):
    options = []
    for block in blocks:
        if block["priority"] is None:
            continue
        for name in types:
            spec = INTERVENTIONS[name]
            units = int(block["area_ha"] * spec["units_per_ha"])
            cost = units * spec["unit_cost"]
            if units and cost <= budget:
                options.append(
                    {
                        "block_id": block["id"],
                        "intervention": name,
                        "units": units,
                        "cost": cost,
                        "benefit": round(block["priority"] * block["area_ha"] * spec["effect"], 3),
                    }
                )
    if not options:
        return {"allocations": [], "spent": 0, "benefit": 0}
    ids = sorted({o["block_id"] for o in options})
    matrix = np.array(
        [[o["cost"] for o in options]] + [[int(o["block_id"] == i) for o in options] for i in ids]
    )
    result = milp(
        c=-np.array([o["benefit"] for o in options]),
        integrality=np.ones(len(options)),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(matrix, -np.inf, [budget] + [1] * len(ids)),
        options={"time_limit": 15},
    )
    if not result.success:
        raise RuntimeError("Optimization could not reach an optimum. Try a smaller area.")
    chosen = [o for o, x in zip(options, result.x) if x > 0.5]
    return {
        "allocations": chosen,
        "spent": sum(o["cost"] for o in chosen),
        "benefit": round(sum(o["benefit"] for o in chosen), 2),
    }
