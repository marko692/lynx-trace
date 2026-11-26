"""Façade segments per storey and the building footprint (spec section 7.4)."""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass

import ifcopenshell.util.element
import shapely
from shapely.geometry import Polygon

from . import confidence as C
from . import geometry as G
from . import tolerances as T
from .evidence import null, value
from .orientation import azimuth


@dataclass
class WallFootprint:
    guid: str
    ifc_class: str
    external: object  # True, or None when the IsExternal property is absent (Q17)
    points: list  # plan vertices of the footprint
    zmin: float
    zmax: float
    evidence: list


def _is_external(el):
    pset = ifcopenshell.util.element.get_pset(el, "Pset_WallCommon")
    if not pset or "IsExternal" not in pset or pset["IsExternal"] is None:
        return None
    return bool(pset["IsExternal"])


def wall_candidates(ctx) -> list[WallFootprint]:
    """IfcWall with IsExternal true or absent, and every IfcCurtainWall (spec 7.4, Q17, Q20). Cached."""
    if getattr(ctx, "_walls", None) is not None:
        return ctx._walls
    out = []
    for w in ctx.elements["wall"]:
        ext = _is_external(w)
        if ext is False:
            continue
        m = ctx.meshes.get(w.GlobalId)
        if m is None or m.empty:
            continue
        polys, _ = G.plan_shape([m])
        pts = [p for poly in polys for p in poly.exterior.coords]
        if pts:
            out.append(WallFootprint(w.GlobalId, w.is_a(), ext, pts, m.zmin, m.zmax, [w.GlobalId]))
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
        pts = [p for poly in polys for p in poly.exterior.coords]
        if pts:
            out.append(WallFootprint(cw.GlobalId, cw.is_a(), True, pts, min(m.zmin for m in meshes),
                                     max(m.zmax for m in meshes), ev))
    out.sort(key=lambda w: w.guid)
    ctx._walls = out
    return out


def support(p, q, walls):
    """Apply the support test of spec 7.4 (Q16, Q18) to one segment. Returns (coverage, offset, used)."""
    L = math.hypot(q[0] - p[0], q[1] - p[1])
    ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
    nx, ny = uy, -ux
    intervals, offsets, used = [], [], []
    for w in walls:
        s = [(x - p[0]) * ux + (y - p[1]) * uy for x, y in w.points]
        dn = [(x - p[0]) * nx + (y - p[1]) * ny for x, y in w.points]
        if max(abs(v) for v in dn) > T.WALL_SEARCH_DIST:
            continue
        lo, hi = min(s), max(s)
        span = hi - lo
        ov = max(0.0, min(hi, L) - max(lo, 0.0))
        if span <= 0 or ov < 0.5 * span:
            continue
        intervals.append((max(lo, 0.0), min(hi, L)))
        offsets.append(max(dn))
        used.append(w)
    covered, cur = 0.0, None
    for lo, hi in sorted(intervals):
        if cur is None or lo > cur[1]:
            if cur:
                covered += cur[1] - cur[0]
            cur = [lo, hi]
        else:
            cur[1] = max(cur[1], hi)
    if cur:
        covered += cur[1] - cur[0]
    return min(1.0, covered / L), (statistics.median(offsets) if offsets else None), used


def storey_segments(ctx, st, res):
    if res is None:
        return []
    ring = res.ring
    f2f = st.f2f_vo.get("value")
    elev = st.elevation
    band_lo = elev if elev is not None else None
    band_hi = elev + f2f if (elev is not None and f2f is not None) else None
    cands = []
    for w in wall_candidates(ctx):
        if band_lo is None or band_hi is None:
            continue
        overlap = min(w.zmax, band_hi) - max(w.zmin, band_lo)
        if overlap > T.SPAN_TOL:
            cands.append(w)
    tn_conf = C.LOW if _north_assumed(ctx) else C.HIGH
    out = []
    n = len(ring)
    for i in range(n):
        p, q = ring[i], ring[(i + 1) % n]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L <= 0:
            continue
        d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        normal = (d[1], -d[0])
        cov, off, used = support(p, q, cands)
        conf = C.worst(res.confidence, tn_conf, st.f2f_vo.get("confidence"))
        warnings = []
        if any(w.external is None for w in used):
            conf = C.worst(conf, C.TRIGGERS["class_inferred"])
            warnings.append("supported by wall(s) without an IsExternal property, accepted by the geometric "
                            "support test (QUESTIONS.md Q17)")
        reasons = {}
        if off is None:
            reasons["offset_slab_to_wall"] = "no supporting wall or curtain wall within 0.5 m of this segment"
        if f2f is None:
            reasons["height"] = "the storey's floor_to_floor could not be computed: " + st.f2f_vo.get("reason", "")
        ev = list(res.guids) + [g for w in used for g in w.evidence] + [ctx.project.GlobalId]
        seg = {
            "start": [p[0], p[1]], "end": [q[0], q[1]], "length": L, "height": f2f,
            "azimuth": azimuth(normal, ctx.north),
            "plane": {"origin": [p[0], p[1], elev if elev is not None else 0.0], "normal": [normal[0], normal[1], 0.0]},
            "wall_coverage": cov, "offset_slab_to_wall": off,
            "supporting_walls": [w.guid for w in used],
            "method": ("edge of the storey slab outline; height = floor_to_floor; azimuth of the outward normal "
                       "(d.y, -d.x), clockwise from true north; wall_coverage and offset from IfcWall (IsExternal "
                       f"true or absent) and IfcCurtainWall footprints within {T.WALL_SEARCH_DIST} m of the line "
                       "that overlap at least half of their own span"),
            "evidence": _uniq(ev), "confidence": conf,
        }
        if reasons:
            seg["reasons"] = reasons
        if warnings:
            seg["warnings"] = warnings
        out.append(seg)
    return out


def _north_assumed(ctx) -> bool:
    return any(w["code"] == "TRUE_NORTH_ASSUMED" for w in ctx.log.warnings)


def _uniq(seq):
    out = []
    for s in seq:
        if s and s not in out:
            out.append(s)
    return out


def footprint(ctx, slab_results: dict) -> dict:
    rings = [(r.ring, r) for r in slab_results.values() if r is not None]
    if not rings:
        reason = "no storey has a slab outline"
        ev = [ctx.project.GlobalId]
        return {"length": null(reason, ev), "width": null(reason, ev), "rotation": null(reason, ev)}
    union = shapely.union_all([Polygon(rg) for rg, _ in rings], grid_size=T.SNAP)
    rect = G.min_rect(union)
    guids = _uniq([g for _, r in rings for g in r.guids])
    conf = C.worst(*(r.confidence for _, r in rings))
    if rect is None:
        reason = "the union of the storey outlines has no area"
        return {"length": null(reason, guids), "width": null(reason, guids), "rotation": null(reason, guids)}
    method = "minimum rotated rectangle of the union of all storey slab outlines"
    rot = azimuth(rect.direction, ctx.north) % 180.0
    rot_conf = C.worst(conf, C.LOW if _north_assumed(ctx) else C.HIGH)
    warnings = None
    if rect.ambiguous:
        rot_conf = C.worst(rot_conf, C.TRIGGERS["ambiguous"])
        warnings = ["the rectangle's sides differ by less than 1 mm, so the long axis is ambiguous (Q21)"]
        ctx.log.warn("FOOTPRINT_AXIS_AMBIGUOUS", "The footprint rectangle is square within 1 mm; the rotation is "
                     "ambiguous.", guids[:1])
    return {
        "length": value(rect.long, "m", f"long side of the {method}", guids, conf),
        "width": value(rect.short, "m", f"short side of the {method}", guids, conf),
        "rotation": value(rot, "deg", f"azimuth of the long axis of the {method}, clockwise from true north, "
                          "in [0, 180)", guids + [ctx.project.GlobalId], rot_conf, warnings=warnings),
    }
