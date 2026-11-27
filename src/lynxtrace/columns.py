"""Columns per storey (spec section 7.5)."""
from __future__ import annotations

import math

import ifcopenshell.util.element
import numpy as np
from shapely.geometry import MultiPoint

from . import confidence as C
from . import geometry as G
from . import tolerances as T

MULLION_TYPES = ("MULLION", "PLATE")


def _shape_label(fill: float) -> str:
    if fill >= T.RECT_FILL_MIN:
        return "rectangular"
    if T.CIRC_FILL_MIN <= fill <= T.CIRC_FILL_MAX:
        return "circular"
    return "other"


def _end_section(mesh, z):
    sec = G.section_at(mesh, z)
    if sec is not None and not sec.is_empty:
        return sec
    pts = mesh.verts[np.abs(mesh.verts[:, 2] - z) < 1e-3][:, :2]
    if len(pts) == 0:
        return None
    hull = MultiPoint([tuple(p) for p in pts]).convex_hull
    return hull


def _is_mullion(member) -> bool:
    try:
        t = ifcopenshell.util.element.get_predefined_type(member)
    except Exception:
        t = getattr(member, "PredefinedType", None)
    if t in MULLION_TYPES:
        return True
    agg = ifcopenshell.util.element.get_aggregate(member)
    return agg is not None and agg.is_a("IfcCurtainWall")


def measure(mesh):
    """Geometric measures of one column-like element."""
    polys, restored = G.plan_shape([mesh])
    if not polys:
        return None
    from shapely.geometry import MultiPolygon
    fp = polys[0] if len(polys) == 1 else MultiPolygon(polys)
    base, top = mesh.zmin, mesh.zmax
    h = top - base
    bottom = _end_section(mesh, base)
    upper = _end_section(mesh, top)
    if bottom is not None and upper is not None:
        b, u = bottom.centroid, upper.centroid
        horiz = math.hypot(u.x - b.x, u.y - b.y)
        lean = math.degrees(math.atan2(horiz, h)) if h > 0 else 90.0
        bottom_pt = (b.x, b.y, base)
        top_pt = (u.x, u.y, top)
    else:
        lean, bottom_pt, top_pt = None, None, None
    inclined = lean is not None and lean > T.LEAN_LIMIT_DEG
    sec_geom = bottom if (inclined and bottom is not None) else fp
    rect = G.min_rect(sec_geom)
    fill = sec_geom.area / (rect.long * rect.short) if rect else 0.0
    plan_rect = G.min_rect(fp)
    return {
        "footprint": fp, "area": fp.area, "position": (fp.centroid.x, fp.centroid.y), "base": base, "top": top,
        "height": h, "lean": lean, "inclined": inclined, "bottom_pt": bottom_pt, "top_pt": top_pt,
        "rect": rect, "fill": fill, "max_plan_dim": plan_rect.long if plan_rect else None, "restored": restored,
    }


def _proxy_rule(m) -> tuple[bool, str]:
    if m["lean"] is None:
        return False, "lean could not be measured"
    checks = [
        (m["height"] >= T.PROXY_MIN_HEIGHT, f"height {m['height']:.3f} m < {T.PROXY_MIN_HEIGHT} m"),
        (m["max_plan_dim"] is not None and m["height"] >= T.PROXY_MIN_SLENDERNESS * m["max_plan_dim"],
         "height below four times the largest plan dimension"),
        (m["area"] <= T.PROXY_MAX_FOOTPRINT, f"footprint {m['area']:.3f} m2 > {T.PROXY_MAX_FOOTPRINT} m2"),
        (m["lean"] < T.LEAN_LIMIT_DEG, f"lean {m['lean']:.2f} degrees is not below {T.LEAN_LIMIT_DEG}"),
    ]
    for ok, why in checks:
        if not ok:
            return False, why
    return True, ""


def extract(ctx) -> dict:
    log = ctx.log
    out: dict[str, list] = {}
    candidates = [(e, False) for e in ctx.elements["column"]]
    mullions = []
    for e in ctx.elements["proxy"]:
        candidates.append((e, True))
    for e in ctx.elements["member"]:
        if _is_mullion(e):
            mullions.append(e.GlobalId)
            continue
        candidates.append((e, True))
    if mullions:
        log.warn("PROXY_RULE_MULLIONS_EXCLUDED", f"{len(mullions)} IfcMember element(s) typed MULLION or PLATE, or "
                 "part of an IfcCurtainWall, were not tested against the proxy rule (QUESTIONS.md Q22).",
                 mullions[:20])
    located = [st for st in ctx.storeys if st.elevation is not None]
    for el, by_rule in candidates:
        g = el.GlobalId
        mesh = ctx.meshes.get(g)
        if mesh is None or mesh.empty:
            if not by_rule:
                log.warn("COLUMN_NO_GEOMETRY", f"IfcColumn {el.Name!r} has no geometry; it is not reported.", [g])
            continue
        m = measure(mesh)
        if m is None or m["rect"] is None:
            if not by_rule:
                log.warn("COLUMN_NO_FOOTPRINT", f"IfcColumn {el.Name!r} projects to no area in plan.", [g])
            continue
        if by_rule:
            ok, _ = _proxy_rule(m)
            if not ok:
                continue
        st = ctx.where.get(g)
        if st is None:
            log.warn("COLUMN_UNASSIGNED", f"{el.is_a()} {el.Name!r} belongs to no storey and is not reported.", [g])
            continue
        conf = C.for_triggers(["class_inferred"]) if by_rule else C.HIGH
        if not m["restored"]:
            conf = C.worst(conf, C.TRIGGERS["geometry_repaired"])
        if m["lean"] is None:
            conf = C.worst(conf, C.MEDIUM)
        sec = sorted((m["rect"].long, m["rect"].short), reverse=True)
        method = ("IfcColumn geometry" if not by_rule else
                  f"{el.is_a()} reported as a column by the proxy rule (at least {T.PROXY_MIN_HEIGHT} m high, height "
                  f"at least {T.PROXY_MIN_SLENDERNESS:g} times its largest plan dimension, footprint at most "
                  f"{T.PROXY_MAX_FOOTPRINT} m2, lean below {T.LEAN_LIMIT_DEG} degree)")
        method += ("; position = centroid of the plan footprint; base_z and top_z = vertical extent of the mesh; "
                   "section = sides of the minimum rotated rectangle of the "
                   + ("bottom footprint (inclined column, QUESTIONS.md Q23)" if m["inclined"] else "plan footprint")
                   + "; shape from the fill ratio (informative only)")
        col = {
            "global_id": g, "ifc_class": el.is_a(),
            "position": list(m["position"]), "base_z": m["base"], "top_z": m["top"],
            "section": sec, "shape": _shape_label(m["fill"]), "fill_ratio": m["fill"],
            "inclined": m["inclined"],
            "method": method, "evidence": [g], "confidence": conf,
        }
        if m["lean"] is not None:
            col["lean"] = m["lean"]
        if m["inclined"]:
            col["bottom_point"] = list(m["bottom_pt"])
            col["top_point"] = list(m["top_pt"])
        spans = [s for s in located if m["base"] - T.SPAN_TOL <= s.elevation < m["top"] - T.SPAN_TOL]
        if len(spans) > 1:
            col["spans_storeys"] = [s.guid for s in spans]
        out.setdefault(st.guid, []).append(col)
    for k in out:
        out[k].sort(key=lambda c: (round(c["position"][1], 3), round(c["position"][0], 3), c["global_id"]))
    return out
