"""Units (spec section 7).

The geometry engine returns metres whatever the project unit (checked in the IfcOpenShell 0.9
documentation and by tests on the S2_mm fixture). Attribute values, such as storey elevations,
RefElevation and quantity values, are in project units and need the unit scale.
"""
from __future__ import annotations

import ifcopenshell.util.unit


def length_scale(f) -> float:
    """Factor from project length units to metres (0.001 for a millimetre project)."""
    return float(ifcopenshell.util.unit.calculate_unit_scale(f, "LENGTHUNIT"))


def area_scale(f) -> float:
    """Factor from project area units to square metres."""
    return float(ifcopenshell.util.unit.calculate_unit_scale(f, "AREAUNIT"))


def named_unit_scale(unit) -> float | None:
    """Scale of an IfcNamedUnit to SI (for IfcProjectedCRS.MapUnit)."""
    if unit is None:
        return None
    try:
        return float(ifcopenshell.util.unit.get_named_unit_scale(unit))
    except Exception:
        return None


def compound_to_degrees(c) -> float | None:
    """IfcCompoundPlaneAngleMeasure (degrees, minutes, seconds, millionths of a second, one sign)."""
    if c is None:
        return None
    parts = list(c) + [0] * (4 - len(c))
    d, m, s, us = (int(x) for x in parts[:4])
    return d + m / 60.0 + s / 3600.0 + us / 3.6e9
