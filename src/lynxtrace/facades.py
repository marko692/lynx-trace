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
from .storeys import slab_class, slab_type

SAMPLE_INSET = 0.25  # addendum A1: samples 0.25 m inside the outline
SAMPLE_T = (0.25, 0.5, 0.75)  # quarter points and midpoint
ABOVE_TOL = 0.001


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
        if elev is None:
            warnings.append("storey elevation is missing; plane origin Z is set to 0.0 (rule R3 flag)")
        if off is None:
            reasons["offset_slab_to_wall"] = (
                "storey has no elevation or floor-to-floor height, so no wall band could be searched"
                if (band_lo is None or band_hi is None)
                else f"no supporting wall or curtain wall within {T.WALL_SEARCH_DIST} m of this segment"
            )
        if f2f is None:
            reasons["height"] = "the storey's floor_to_floor could not be computed: " + st.f2f_vo.get("reason", "")
        ev = list(res.guids) + [g for w in used for g in w.evidence] + [ctx.project.GlobalId]
        seg_line = shapely.LineString([p, q])
        for b in res.bridges:  # a segment running along a wall-gap bridge lists its slabs and walls
            if b["poly"].boundary.intersection(seg_line).length > 1e-6:
                ev += b["slabs"] + b["walls"]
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
        seg["opening"] = opening(ctx, st, res, p, q, L, f2f, conf)
        seg["existing_openings"] = existing_openings(ctx, st, p, q, L, used, seg["opening"].get("slab_top"), f2f)
        if reasons:
            seg["reasons"] = reasons
        if warnings:
            seg["warnings"] = warnings
        out.append(seg)
    _one_segment_per_opening(out)
    return out


def _line_distance(seg, c) -> float:
    (px, py), (qx, qy) = seg["start"], seg["end"]
    L = seg["length"]
    return abs((c[0] - px) * (qy - py) / L - (c[1] - py) * (qx - px) / L)


def _one_segment_per_opening(segs) -> None:
    """A window or door that qualifies for several segments of one storey (two parallel segments on either side of a
    narrow slot in the outline, both supported by its host wall) is kept only on the segment whose line is nearest to
    its centre; on a tie, on the first segment in order (Q73)."""
    best = {}
    for i, s in enumerate(segs):
        for o in s["existing_openings"]:
            d = round(_line_distance(s, o["center"]), 6)
            if o["global_id"] not in best or d < best[o["global_id"]][0]:
                best[o["global_id"]] = (d, i)
    for i, s in enumerate(segs):
        s["existing_openings"] = [o for o in s["existing_openings"] if best[o["global_id"]][1] == i]


def ceiling_candidates(ctx):
    """Elements that can be 'the slab above' (Q41): IfcSlab other than LANDING, IfcRoof and roof parts. Cached."""
    cached = getattr(ctx, "_ceilings", None)
    if cached is not None:
        return cached
    els = [e for e in ctx.elements["slab"] if slab_type(e) != "LANDING"]
    els += ctx.elements["roof"] + [e for e in ctx.elements["roof_part"] if slab_type(e) != "LANDING"]
    seen, out = set(), []
    for e in els:
        m = ctx.meshes.get(e.GlobalId)
        if m is None or m.empty or e.GlobalId in seen:
            continue
        seen.add(e.GlobalId)
        out.append((e.GlobalId, e.is_a(), m))
    out.sort(key=lambda t: t[0])
    ctx._ceilings = out
    return out


def opening(ctx, st, res, p, q, L, f2f, seg_conf):
    """Façade opening of one segment (addendum A1, Q41, Q42)."""
    ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
    inx, iny = -uy, ux  # inward normal of a counter-clockwise ring
    poly = Polygon(res.ring)
    own = [(g, ctx.meshes[g]) for g in res.guids]
    cands = ceiling_candidates(ctx)
    best = None  # (clear, top, underside, lower guid, upper guid, upper class)
    valid = missing_above = 0
    inclined_above = False
    for t in SAMPLE_T:
        x = p[0] + ux * L * t + inx * SAMPLE_INSET
        y = p[1] + uy * L * t + iny * SAMPLE_INSET
        if not poly.contains(shapely.Point(x, y)):
            continue
        tops = [(float(h.max()), g) for g, m in own for h in [m.z_hits(x, y)] if len(h)]
        if not tops:
            continue
        top, low_g = max(tops)
        valid += 1
        above = []
        for g, cls, m in cands:
            h, sl = m.z_hits(x, y, return_slope=True)
            if len(h) and float(h.min()) > top + ABOVE_TOL:
                k = int(h.argmin())
                above.append((float(h[k]), g, cls, float(sl[k])))
        if not above:
            missing_above += 1
            continue
        under, up_g, up_cls, up_slope = min(above)
        if up_slope > T.INCLINED_ABOVE_DEG:
            inclined_above = True
        c = under - top
        if best is None or c < best[0] - 1e-12:
            best = (c, top, under, low_g, up_g, up_cls)
    out = {"length": L, "clear_height": None, "floor_to_floor": f2f, "area": None, "slab_top": None}
    method = ("clear_height = underside of the lowest slab or roof above minus the top of this storey's slab, "
              "smallest over samples at the quarter points and midpoint of the segment, 0.25 m inside the outline; "
              "area = length x clear_height")
    if best is None:
        reason = ("no sample point 0.25 m inside the outline lies on this storey's slab" if valid == 0 else
                  "no IfcSlab or IfcRoof lies above this storey's slab at the sample points")
        out.update({"method": method, "evidence": list(res.guids[:1]), "confidence": seg_conf,
                    "reasons": {"clear_height": reason, "area": reason}})
        return out
    c, top, under, low_g, up_g, up_cls = best
    conf = seg_conf
    warnings = []
    if missing_above:
        conf = C.worst(conf, C.MEDIUM)
        warnings.append(f"{missing_above} of {valid} sample points have nothing above; the others decide")
    if up_cls != "IfcSlab":
        method += f"; the element above is an {up_cls}"
    if inclined_above:
        conf = C.worst(conf, C.MEDIUM)
        method += (f"; the element above is inclined by more than {T.INCLINED_ABOVE_DEG:g} degree, so the clear "
                   "height holds at the sample points only")
    out.update({"clear_height": c, "area": L * c, "slab_top": top, "method": method, "evidence": [low_g, up_g],
                "confidence": conf})
    if warnings:
        out["warnings"] = warnings
    return out


def _host_wall(el):
    """The wall a window or door fills: IfcRelFillsElement -> IfcOpeningElement -> IfcRelVoidsElement."""
    for rel in getattr(el, "FillsVoids", None) or []:
        op = rel.RelatingOpeningElement
        for v in getattr(op, "VoidsElements", None) or []:
            return v.RelatingBuildingElement
    return None


def existing_openings(ctx, st, p, q, L, used_walls, slab_top, f2f) -> list:
    """Windows and doors in the walls that support this segment (addendum A3, Should; Q48). A window or door with no
    host-wall relationship at all is attached when its centre lies within OPENING_ATTACH_DIST of the segment's line,
    with medium confidence (addendum 2, B8 Should; Q78)."""
    hosts = {w.guid: w for w in used_walls}
    hostmap = getattr(ctx, "_hostmap", None)  # host wall of every window and door, looked up once per file
    if hostmap is None:
        hostmap = {el.GlobalId: _host_wall(el) for el in ctx.elements["window"] + ctx.elements["door"]}
        ctx._hostmap = hostmap
    ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
    nx, ny = uy, -ux
    base = slab_top if slab_top is not None else st.elevation
    out = []
    for el in ctx.elements["window"] + ctx.elements["door"]:
        host = hostmap[el.GlobalId]
        if host is not None and host.GlobalId not in hosts:
            continue
        m = ctx.meshes.get(el.GlobalId)
        if m is None or m.empty:
            continue
        xy = m.verts[:, :2]
        s = (xy[:, 0] - p[0]) * ux + (xy[:, 1] - p[1]) * uy
        dn = (xy[:, 0] - p[0]) * nx + (xy[:, 1] - p[1]) * ny
        smin, smax = float(s.min()), float(s.max())
        sc = (smin + smax) / 2
        if not (0.0 <= sc <= L):
            continue
        band_base = st.elevation if st.elevation is not None else base
        if host is None and (band_base is None or f2f is None):
            continue
        if band_base is not None and f2f is not None and not (band_base - T.SPAN_TOL <= m.zmin < band_base + f2f - T.SPAN_TOL):
            continue
        dc = (float(dn.min()) + float(dn.max())) / 2
        if host is None and abs(dc) > T.OPENING_ATTACH_DIST:
            continue
        w = hosts[host.GlobalId] if host is not None else None
        out.append({
            "global_id": el.GlobalId, "ifc_class": el.is_a(),
            "center": [p[0] + ux * sc + nx * dc, p[1] + uy * sc + ny * dc],
            "position": sc, "start": smin, "end": smax, "width": smax - smin,
            "sill_height": (m.zmin - base) if base is not None else None, "height": m.zmax - m.zmin,
            "evidence": [el.GlobalId, host.GlobalId] if host is not None else [el.GlobalId],
            "confidence": (C.for_triggers(["attached_by_geometry"]) if w is None else
                           C.HIGH if w.external is True else C.for_triggers(["class_inferred"])),
            "attached_by": "host wall" if host is not None else "geometry",
        })
    out.sort(key=lambda o: (round(o["position"], 3), o["global_id"]))
    return out


def opening_counts(ctx, st, segs) -> dict:
    """Windows and doors in the storey's band, and how many of each were attached to a façade segment
    (addendum 2, B8; Q72). The band is the storey elevation to elevation plus floor-to-floor."""
    f2f = st.f2f_vo.get("value")
    if st.elevation is None or f2f is None:
        return null("the storey has no elevation or no floor-to-floor height, so it has no band", [st.guid])
    attached = {o["global_id"] for s in segs for o in s.get("existing_openings", [])}
    counts = {"windows_in_band": 0, "doors_in_band": 0, "windows_attached": 0, "doors_attached": 0}
    ev = [st.guid]
    for key, els in (("windows", ctx.elements["window"]), ("doors", ctx.elements["door"])):
        for el in els:
            m = ctx.meshes.get(el.GlobalId)
            if m is None or m.empty or not (st.elevation - T.SPAN_TOL <= m.zmin < st.elevation + f2f - T.SPAN_TOL):
                continue
            counts[f"{key}_in_band"] += 1
            if el.GlobalId in attached:
                counts[f"{key}_attached"] += 1
                ev.append(el.GlobalId)
    return value(counts, "1", "IfcWindow and IfcDoor elements whose lowest point lies in the storey's band "
                 "(elevation to elevation plus floor-to-floor), and how many of them are attached to a façade segment "
                 "as existing openings; interior doors count too", ev, C.HIGH)


def storey_totals(st, segs, res) -> dict:
    """facade.total_length and facade.total_opening_area of one storey (addendum A1, Q43)."""
    if res is None or not segs:
        reason = "the storey has no slab outline, so it has no façade segments"
        return {"total_length": null(reason, [st.guid]), "total_opening_area": null(reason, [st.guid])}
    ev = _uniq([g for s in segs for g in s["evidence"]])
    conf = C.worst(*(s["confidence"] for s in segs))
    total = value(sum(s["length"] for s in segs), "m", "sum of the lengths of this storey's façade segments",
                  ev, conf)
    missing = [i for i, s in enumerate(segs) if s["opening"]["area"] is None]
    if missing:
        area = null(f"the clear height of {len(missing)} of {len(segs)} segments is null, so no total is given",
                    ev)
    else:
        oev = _uniq(ev + [g for s in segs for g in s["opening"]["evidence"]])
        area = value(sum(s["opening"]["area"] for s in segs), "m2", "sum of the opening areas (length x clear "
                     "height) of this storey's façade segments", oev,
                     C.worst(conf, *(s["opening"]["confidence"] for s in segs)))
    return {"total_length": total, "total_opening_area": area}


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
