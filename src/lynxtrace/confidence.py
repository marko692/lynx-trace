"""Confidence levels and their fixed triggers (spec section 8, docs/confidence.md).

high:   computed from geometry of elements with the expected IFC class, and any available
        cross-check agrees.
medium: computed, but a class or type was inferred by rule, an attribute was missing and
        replaced from geometry, or no cross-check was available where one is defined.
low:    an assumption was used, a cross-check disagrees, or the geometry had to be repaired.
"""
from __future__ import annotations

HIGH = "high"
MEDIUM = "medium"
LOW = "low"
LEVELS = (HIGH, MEDIUM, LOW)
_RANK = {HIGH: 2, MEDIUM: 1, LOW: 0}

# Trigger names, used in method texts and docs/confidence.md.
TRIGGERS = {
    "class_inferred": MEDIUM,  # class or type inferred by rule (proxy rule, untyped slab, wall without IsExternal)
    "attribute_replaced": MEDIUM,  # attribute missing and replaced from geometry (storey elevation)
    "no_cross_check": MEDIUM,  # a cross-check is defined but no data for it exists
    "assumption": LOW,  # an assumption was used (true north default)
    "cross_check_disagrees": LOW,
    "geometry_repaired": LOW,
    "ambiguous": LOW,  # a value is not uniquely defined by the geometry (Q21), or slabs joined across a wall of unknown kind
    "slabs_joined_across_wall": MEDIUM,  # floor plate joined across a wall gap (addendum 2, B2)
    "attached_by_geometry": MEDIUM,  # window or door without a host-wall relationship, attached by position (B8)
}


def worst(*levels: str | None) -> str:
    present = [lv for lv in levels if lv]
    if not present:
        return HIGH
    return min(present, key=lambda lv: _RANK[lv])


def for_triggers(triggers) -> str:
    return worst(HIGH, *(TRIGGERS[t] for t in triggers))
