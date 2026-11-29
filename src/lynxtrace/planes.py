"""Façade planes across storeys and the open-façade totals (addendum 1, A2; Q44 to Q46)."""
from __future__ import annotations

import math

from . import confidence as C
from .evidence import null, value
from .orientation import azimuth

PLANE_ANGLE_DEG = 0.1  # direction within 0.1 degrees
PLANE_OFFSET = 0.010  # perpendicular offset within 10 mm
COLUMN_DIST = 1.0  # columns within 1.0 m of the plane in plan
BAY_MERGE = 0.001  # column positions within 1 mm count as one (Q45)


def _uniq(seq):
    out, seen = [], set()
    for s in seq:
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


class _Plane:
    def __init__(self, p0, d):
        self.p0, self.d = p0, d
        self.members = []  # (storey doc, position, segment)

    def accepts(self, seg) -> bool:
        (x0, y0), (x1, y1) = seg["start"], seg["end"]
        L = math.hypot(x1 - x0, y1 - y0)
        dx, dy = (x1 - x0) / L, (y1 - y0) / L
        ang = math.degrees(math.atan2(self.d[0] * dy - self.d[1] * dx, self.d[0] * dx + self.d[1] * dy))
        if abs(ang) > PLANE_ANGLE_DEG:
            return False
        nx, ny = self.d[1], -self.d[0]
        for x, y in ((x0, y0), (x1, y1)):
            if abs((x - self.p0[0]) * nx + (y - self.p0[1]) * ny) > PLANE_OFFSET:
                return False
        return True

    def t(self, pt):
        return (pt[0] - self.p0[0]) * self.d[0] + (pt[1] - self.p0[1]) * self.d[1]


def build(ctx, storey_docs: list[dict]) -> tuple[list[dict], dict]:
    """Return (facade_planes, open_facade value objects)."""
    planes: list[_Plane] = []
    for sd in storey_docs:
        for pos, seg in enumerate(sd["facade_segments"]):
            for pl in planes:
                if pl.accepts(seg):
                    pl.members.append((sd, pos, seg))
                    break
            else:
                (x0, y0), (x1, y1) = seg["start"], seg["end"]
                L = math.hypot(x1 - x0, y1 - y0)
                pl = _Plane((x0, y0), ((x1 - x0) / L, (y1 - y0) / L))
                pl.members.append((sd, pos, seg))
                planes.append(pl)
    out = [_plane_doc(ctx, pl, storey_docs) for pl in planes]
    return out, _totals(ctx, out)


def _plane_doc(ctx, pl: _Plane, storey_docs) -> dict:
    intervals = sorted((min(pl.t(s["start"]), pl.t(s["end"])), max(pl.t(s["start"]), pl.t(s["end"])))
                       for _, _, s in pl.members)
    length, cur = 0.0, None
    for lo, hi in intervals:
        if cur is None or lo > cur[1]:
            if cur:
                length += cur[1] - cur[0]
            cur = [lo, hi]
        else:
            cur[1] = max(cur[1], hi)
    length += cur[1] - cur[0]
    tmin, tmax = intervals[0][0], max(hi for _, hi in intervals)
    d = pl.d
    start = (pl.p0[0] + d[0] * tmin, pl.p0[1] + d[1] * tmin)
    end = (pl.p0[0] + d[0] * tmax, pl.p0[1] + d[1] * tmax)
    normal = (d[1], -d[0])

    levels, tops, reasons, warnings = {}, [], {}, []
    level_from_elevation = False
    for sd, _, s in pl.members:
        z = s["opening"].get("slab_top")
        if z is None:
            z = (sd.get("elevation") or {}).get("value")
            level_from_elevation = z is not None or level_from_elevation
        if z is None:
            continue
        levels[sd["index"]] = max(levels.get(sd["index"], z), z)
        if s.get("height") is not None:
            tops.append(z + s["height"])
    if levels and tops and len(tops) == len(pl.members):
        base = min(levels.values())
        height = max(tops) - base
    else:
        base = min(levels.values()) if levels else None
        height = None
        reasons["height"] = "a member segment has no floor-to-floor height or no slab level"
    if level_from_elevation:
        warnings.append("for at least one storey the slab top could not be sampled; its elevation is used")
    if base is None:
        warnings.append("no slab top or storey elevation available; plane origin Z is set to 0.0 (rule R3 flag)")
    areas = [s["length"] * s["height"] for _, _, s in pl.members if s.get("height") is not None]
    area = sum(areas) if len(areas) == len(pl.members) else None
    if area is None:
        reasons["area"] = "a member segment has no floor-to-floor height"

    member_storeys = {sd["index"] for sd, _, _ in pl.members}
    cols = []
    ext = tmax - tmin
    for sd in storey_docs:
        if sd["index"] not in member_storeys:
            continue
        for c in sd["columns"]:
            x, y = c["position"]
            off = (x - start[0]) * normal[0] + (y - start[1]) * normal[1]
            along = (x - start[0]) * d[0] + (y - start[1]) * d[1]
            if abs(off) <= COLUMN_DIST and -1e-9 <= along <= ext + 1e-9:
                cols.append({"distance": along, "global_id": c["global_id"], "storey_index": sd["index"],
                             "offset": off})
    cols.sort(key=lambda c: (round(c["distance"], 3), c["storey_index"], c["global_id"]))
    distinct = []
    for c in cols:
        if not distinct or c["distance"] - distinct[-1] > BAY_MERGE:
            distinct.append(c["distance"])
    bays = [b - a for a, b in zip(distinct[:-1], distinct[1:])]

    conf = C.worst(*(s["confidence"] for _, _, s in pl.members))
    if level_from_elevation:
        conf = C.worst(conf, C.MEDIUM)
    doc = {
        "origin": [start[0], start[1], base if base is not None else 0.0],
        "direction": [d[0], d[1]],
        "normal": [normal[0], normal[1], 0.0],
        "azimuth": azimuth(normal, ctx.north),
        "extent": {"start": [start[0], start[1]], "end": [end[0], end[1]]},
        "length": length,
        "height": height,
        "area": area,
        "storey_levels": [levels[k] for k in sorted(levels)],
        "segments": [{"storey_index": sd["index"], "segment_position": pos} for sd, pos, _ in pl.members],
        "columns_along": cols,
        "bays": bays,
        "method": ("segments of all storeys on one vertical plane (direction within 0.1 degrees, offset within "
                   "10 mm); length = measure of the union of their intervals along direction; height = highest "
                   "slab top plus floor-to-floor minus lowest slab top; area = sum of member length x "
                   "floor-to-floor; columns within 1.0 m in plan"),
        "evidence": _uniq([g for _, _, s in pl.members for g in s["evidence"]]),
        "confidence": conf,
    }
    if reasons:
        doc["reasons"] = reasons
    if warnings:
        doc["warnings"] = warnings
    return doc


def _totals(ctx, planes: list[dict]) -> dict:
    if not planes:
        reason = "no façade segments, so no façade planes"
        ev = [ctx.project.GlobalId]
        return {"total_length": null(reason, ev), "total_area": null(reason, ev)}
    ev = _uniq([g for p in planes for g in p["evidence"]])
    conf = C.worst(*(p["confidence"] for p in planes))
    total_length = value(sum(p["length"] for p in planes), "m", "sum of the lengths of all façade planes", ev, conf)
    missing = [p for p in planes if p["area"] is None]
    if missing:
        total_area = null(f"the area of {len(missing)} of {len(planes)} façade planes is null, so no total is "
                          "given", ev)
    else:
        total_area = value(sum(p["area"] for p in planes), "m2", "sum of the façade plane areas (each: sum of its "
                           "segments' length x floor-to-floor)", ev, conf)
    return {"total_length": total_length, "total_area": total_area}
