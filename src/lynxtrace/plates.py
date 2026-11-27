"""One floor plate from several slabs (addendum 2, B2; QUESTIONS.md Q53 to Q56).

A storey's floor slabs often do not touch: precast elements have joints, and slabs modelled room by
room stop at the walls. They are joined by evidence, in this order:

1. Union: the union of the plan projections of the floor slabs; its polygons are the parts.
2. Joints: a morphological closing at SLAB_JOINT_MAX (buffer out by half, in by half, mitre joins).
   Of the area it adds, only pieces that touch two or more different parts are kept (bridges); a
   piece touching one part is a notch or slot of that part and is discarded.
3. Wall gaps: the same at SLAB_WALL_GAP_MAX; a bridge is kept only where wall footprints cover at
   least WALL_BRIDGE_MIN_COVER of its area.
4. External walls separate: no bridge where walls with IsExternal TRUE make up more than half of its
   covered area.
5. The largest polygon is the floor plate.

All set operations run on the 0.5 mm snap grid; afterwards the original slab vertices are restored
(Q4), so the buffering adds no floating-point noise to the outline.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import ifcopenshell.util.element
import shapely
from shapely.geometry import GeometryCollection, Polygon
from shapely.geometry.polygon import orient

from . import geometry as G
from . import tolerances as T

TOUCH = 1e-6  # a piece touches a part when they are this close (Q53)
MIN_PIECE = 1e-8  # pieces smaller than this (m2) are numerical dust


@dataclass
class WallPlan:
    guid: str
    ifc_class: str
    external: object  # True, False or None (no IsExternal property)
    poly: object  # shapely Polygon or MultiPolygon
    zmin: float
    zmax: float
    evidence: list


@dataclass
class Bridge:
    kind: str  # "joint" or "wall"
    poly: Polygon
    width: float
    walls: list = field(default_factory=list)
    unknown: bool = False  # a covering wall has no IsExternal property
    parts: set = field(default_factory=set)


@dataclass
class Rejected:
    reason: str  # "external" or "cover"
    poly: Polygon
    walls: list
    parts: set


@dataclass
class Plate:
    polygons: list  # final polygons, largest first
    bridges: list
    rejected: list
    parts: list  # polygons after closing the joints


def _is_external(el, pset_name):
    pset = ifcopenshell.util.element.get_pset(el, pset_name)
    if not pset or pset.get("IsExternal") is None:
        return None
    return bool(pset["IsExternal"])


def wall_plans(ctx) -> list[WallPlan]:
    """Plan footprints of every IfcWall and IfcCurtainWall, with their IsExternal value. Cached."""
    cached = getattr(ctx, "_wall_plans", None)
    if cached is not None:
        return cached
    out = []
    for w in ctx.elements["wall"]:
        m = ctx.meshes.get(w.GlobalId)
        if m is None or m.empty:
            continue
        polys, _ = G.plan_shape([m])
        if polys:
            out.append(WallPlan(w.GlobalId, w.is_a(), _is_external(w, "Pset_WallCommon"),
                                shapely.union_all(polys), m.zmin, m.zmax, [w.GlobalId]))
    for cw in ctx.elements["curtain_wall"]:
        own = ctx.meshes.get(cw.GlobalId)
        if own is not None and not own.empty:
            meshes, ev = [own], [cw.GlobalId]
        else:
            parts = ifcopenshell.util.element.get_parts(cw) or []
            meshes = [ctx.meshes[p.GlobalId] for p in parts if p.GlobalId in ctx.meshes and not ctx.meshes[p.GlobalId].empty]
            ev = [cw.GlobalId] + [p.GlobalId for p in parts if p.GlobalId in ctx.meshes]
        if not meshes:
            continue
        polys, _ = G.plan_shape(meshes)
        if polys:
            out.append(WallPlan(cw.GlobalId, cw.is_a(), _is_external(cw, "Pset_CurtainWallCommon"),
                                shapely.union_all(polys), min(m.zmin for m in meshes), max(m.zmax for m in meshes), ev))
    out.sort(key=lambda w: w.guid)
    ctx._wall_plans = out
    return out


def band_walls(ctx, z0, z1) -> list[WallPlan]:
    """Walls whose vertical extent overlaps the band z0..z1 by more than 0.01 m, whatever storey holds them."""
    if z0 is None or z1 is None:
        return []
    return [w for w in wall_plans(ctx) if min(w.zmax, z1) - max(w.zmin, z0) > T.SPAN_TOL]


def _closing_pieces(union, r):
    closed = union.buffer(r, join_style="mitre").buffer(-r, join_style="mitre")
    added = shapely.difference(shapely.set_precision(closed, T.SNAP), shapely.set_precision(union, T.SNAP),
                               grid_size=T.SNAP)
    return [p for p in G.polygons_only(added) if p.area > MIN_PIECE]


def _touching(piece, parts):
    return {i for i, p in enumerate(parts) if piece.distance(p) <= TOUCH}


def _width(piece):
    """Gap width of a bridge: the diameter of the largest circle inside it (Q55)."""
    return 2.0 * shapely.maximum_inscribed_circle(piece, 1e-6).length


def _sort_key(p):
    c = p.centroid
    return (-round(p.area, 2), round(c.x, 3), round(c.y, 3))


def join(parts0: list, walls: list[WallPlan], index: G.VertexIndex) -> Plate:
    union = shapely.union_all(parts0, grid_size=T.SNAP)
    parts = G.polygons_only(union)

    bridges = []
    for piece in _closing_pieces(union, T.SLAB_JOINT_MAX / 2):
        idx = _touching(piece, parts)
        if len(idx) >= 2:
            bridges.append(Bridge("joint", piece, _width(piece), parts=idx))
    union2 = shapely.union_all(parts + [b.poly for b in bridges], grid_size=T.SNAP)
    parts2 = G.polygons_only(union2)

    wall_union = shapely.union_all([w.poly for w in walls]) if walls else GeometryCollection()
    ext_union = shapely.union_all([w.poly for w in walls if w.external is True]) if walls else GeometryCollection()
    rejected = []
    for piece in _closing_pieces(union2, T.SLAB_WALL_GAP_MAX / 2):
        idx = _touching(piece, parts2)
        if len(idx) < 2:
            continue
        touching = [w for w in walls if w.poly.intersection(piece).area > MIN_PIECE]
        guids = [w.guid for w in touching]
        covered = piece.intersection(wall_union).area if walls else 0.0
        if covered < T.WALL_BRIDGE_MIN_COVER * piece.area:
            rejected.append(Rejected("cover", piece, guids, idx))
            continue
        ext = piece.intersection(ext_union).area if walls else 0.0
        if ext > T.EXTERNAL_SHARE_MAX * covered:
            rejected.append(Rejected("external", piece, [w.guid for w in touching if w.external is True], idx))
            continue
        bridges.append(Bridge("wall", piece, _width(piece), guids, any(w.external is None for w in touching), idx))

    union3 = shapely.union_all(parts2 + [b.poly for b in bridges if b.kind == "wall"], grid_size=T.SNAP)
    final = []
    for p in G.polygons_only(union3):
        r = G.restore_polygon(p, index)
        final.append(orient(r if r.is_valid and not r.is_empty else p, sign=1.0))
    final.sort(key=_sort_key)
    return Plate(final, bridges, rejected, parts2)


def relation(other: Polygon, plate: Plate) -> tuple[str, list]:
    """Why a polygon was not joined to the floor plate, with the walls that decided it (Q54). The rejected
    gaps between this polygon and the floor plate decide; if there are none, any rejected gap of this polygon."""
    near = [r for r in plate.rejected if r.poly.distance(other) <= TOUCH]
    to_plate = [r for r in near if r.poly.distance(plate.polygons[0]) <= TOUCH]
    near = to_plate or near
    ext = [r for r in near if r.reason == "external"]
    if ext:
        return "beyond an external wall", sorted({g for r in ext for g in r.walls})
    cov = [r for r in near if r.reason == "cover"]
    if cov:
        return "gap not covered by a wall", sorted({g for r in cov for g in r.walls})
    return "gap wider than 0.60 m", []
