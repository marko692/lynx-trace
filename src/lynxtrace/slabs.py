"""Slab dimensions per storey (spec section 7.3)."""
from __future__ import annotations

from dataclasses import dataclass, field

import ifcopenshell.util.element
from shapely.geometry import Polygon

from . import confidence as C
from . import geometry as G
from . import tolerances as T
from .evidence import null, value
from .storeys import UNTYPED, slab_type

# Quantity names checked in the buildingSMART templates shipped with IfcOpenShell (Q13).
QTO_NAMES = {
    "IFC4": ("Qto_SlabBaseQuantities", "Width", "GrossArea", "NetArea"),
}


@dataclass
class SlabResult:
    polygon: Polygon  # largest polygon of the union (restored vertices)
    others: list
    ring: list  # cleaned outline: CCW, collinear merged, starting at lowest Y then X
    guids: list
    confidence: str
    collapsed: int = 0
    warnings: list = field(default_factory=list)


def _qto(slab, schema):
    names = QTO_NAMES.get(schema) or (QTO_NAMES["IFC4"] if schema.startswith("IFC4") else None)
    if names is None:
        return None
    qsets = ifcopenshell.util.element.get_psets(slab, qtos_only=True)
    q = qsets.get(names[0])
    if not q:
        return None
    return {"thickness": q.get(names[1]), "gross": q.get(names[2]), "net": q.get(names[3]), "name": names[0]}


def storey_slab(ctx, st):
    log = ctx.log
    mine = [e for e in ctx.elements["slab"] if ctx.where.get(e.GlobalId) is st]
    used = [e for e in mine if slab_type(e) != "LANDING"]
    nulls = lambda reason, ev: {k: null(reason, ev) for k in
                                ("outline", "area", "gross_area", "length", "width", "thickness", "holes")}
    if not used:
        reason = "the storey contains no IfcSlab" if not mine else "the storey contains only LANDING slabs"
        return nulls(reason, [st.guid]), None
    with_geom = [e for e in used if e.GlobalId in ctx.meshes and not ctx.meshes[e.GlobalId].empty]
    for e in used:
        if e not in with_geom:
            log.warn("SLAB_NO_GEOMETRY", f"Slab {e.Name!r} has no geometry and is left out of the storey outline.",
                     [e.GlobalId])
    if not with_geom:
        return nulls("no slab of this storey has geometry", [st.guid] + [e.GlobalId for e in used]), None
    guids = [e.GlobalId for e in with_geom]
    untyped = [e for e in with_geom if slab_type(e) in UNTYPED]
    base_conf = C.for_triggers(["class_inferred"]) if untyped else C.HIGH
    if untyped:
        log.warn("SLAB_UNTYPED", f"{len(untyped)} slab(s) in storey {st.name!r} have no predefined type or "
                 "NOTDEFINED; they are included.", [e.GlobalId for e in untyped])

    polys, restored = G.plan_shape([ctx.meshes[g] for g in guids])
    if not polys:
        return nulls("the slab geometry projects to no area in plan", [st.guid] + guids), None
    if not restored:
        base_conf = C.worst(base_conf, C.TRIGGERS["geometry_repaired"])
        log.warn("SNAP_NOT_RESTORED", f"Storey {st.name!r}: restoring original vertices after the snap made the "
                 "outline invalid; the snapped outline is used.", guids)
    main, others = polys[0], polys[1:]
    ring = G.merge_collinear(list(main.exterior.coords))
    ring, collapsed = G.collapse_short_edges(ring)
    ring = G.start_lowest(G.ccw(ring))
    if collapsed:
        log.warn("SHORT_EDGES_COLLAPSED", f"Storey {st.name!r}: {collapsed} outline edge(s) shorter than "
                 f"{T.MIN_FACADE_SEGMENT} m collapsed to their midpoint.", guids)
    if others:
        log.warn("SLAB_SEVERAL_POLYGONS", f"Storey {st.name!r}: the slabs form {len(polys)} separate polygons; "
                 "the largest is the outline, the others are listed under outlines_other.", guids)

    gross = Polygon(main.exterior).area
    holes = [Polygon(h).area for h in main.interiors]
    net = gross - sum(holes)
    rect = G.min_rect(Polygon(ring))

    # thickness: area-weighted most common value (Q15) and per-slab cross-check (Q14)
    per = []
    for g in guids:
        m = ctx.meshes[g]
        own, _ = G.plan_shape([m])
        own_gross = sum(Polygon(p.exterior).area for p in own)
        own_net = sum(p.area for p in own)
        per.append({"guid": g, "t": m.zmax - m.zmin, "gross": own_gross, "net": own_net})
    groups: list[list[dict]] = []
    for p in sorted(per, key=lambda d: (d["t"], d["guid"])):
        if groups and abs(p["t"] - groups[-1][0]["t"]) <= T.THICKNESS_GROUP:
            groups[-1].append(p)
        else:
            groups.append([p])
    best = max(groups, key=lambda gr: (sum(d["gross"] for d in gr), -gr[0]["t"]))
    w = sum(d["gross"] for d in best)
    thickness = sum(d["t"] * d["gross"] for d in best) / w if w > 0 else best[0]["t"]
    t_all = [d["t"] for d in per]
    if max(t_all) - min(t_all) > T.THICKNESS_SPREAD_WARN:
        log.warn("SLAB_THICKNESS_VARIES", f"Storey {st.name!r}: slab thicknesses differ by more than "
                 f"{T.THICKNESS_SPREAD_WARN * 1000:.0f} mm: " + ", ".join(f"{d['t']:.3f} m" for d in per), guids)

    t_conf, a_conf = base_conf, base_conf
    missing_qto, disagree_t, disagree_a = [], [], []
    for d, e in zip(per, with_geom):
        q = _qto(e, ctx.f.schema)
        if q is None:
            missing_qto.append(d["guid"])
            continue
        if q["thickness"] is not None:
            qt = float(q["thickness"]) * ctx.scale
            if abs(qt - d["t"]) > T.QTO_LENGTH_TOL:
                disagree_t.append((d["guid"], qt, d["t"]))
        else:
            missing_qto.append(d["guid"])
        for key in ("gross", "net"):
            if q[key] is not None:
                qa = float(q[key]) * ctx.area_scale
                ref = d[key]
                if ref > 0 and abs(qa - ref) / ref > T.QTO_AREA_REL_TOL:
                    disagree_a.append((d["guid"], key, qa, ref))
    if missing_qto:
        t_conf = C.worst(t_conf, C.TRIGGERS["no_cross_check"])
        a_conf = C.worst(a_conf, C.TRIGGERS["no_cross_check"])
    for g, qt, gt in disagree_t:
        log.warn("QTO_THICKNESS_DISAGREES", f"Slab thickness from geometry {gt:.3f} m, quantity set {qt:.3f} m.", [g])
    for g, key, qa, ref in disagree_a:
        log.warn("QTO_AREA_DISAGREES", f"Slab {key} area from geometry {ref:.2f} m2, quantity set {qa:.2f} m2.", [g])
    if disagree_t:
        t_conf = C.worst(t_conf, C.TRIGGERS["cross_check_disagrees"])
    if disagree_a:
        a_conf = C.worst(a_conf, C.TRIGGERS["cross_check_disagrees"])
    xcheck = ("; cross-checked against Qto_SlabBaseQuantities" if not missing_qto else
              "; no quantity-set cross-check available for " + ("all slabs" if len(missing_qto) == len(per)
                                                               else f"{len(missing_qto)} of {len(per)} slabs"))
    n = len(guids)
    union_txt = f"union of the plan projections of {n} IfcSlab mesh{'es' if n > 1 else ''} (LANDING excluded), " \
                f"snapped to {T.SNAP} m before the union"
    outline_vo = value([list(p) for p in ring], "m", f"exterior ring of the largest polygon of the {union_txt}; "
                       "counter-clockwise, collinear vertices merged", guids, base_conf)
    block = {
        "outline": outline_vo,
        "area": value(net, "m2", f"area inside the exterior ring minus the holes; {union_txt}{xcheck}", guids, a_conf),
        "gross_area": value(gross, "m2", f"area inside the exterior ring; {union_txt}{xcheck}", guids, a_conf),
        "length": (value(rect.long, "m", "long side of the minimum rotated rectangle of the outline", guids, base_conf)
                   if rect else null("the outline has no area", guids)),
        "width": (value(rect.short, "m", "short side of the minimum rotated rectangle of the outline", guids, base_conf)
                  if rect else null("the outline has no area", guids)),
        "thickness": value(thickness, "m", "vertical extent of each slab mesh; area-weighted most common value "
                           f"(groups within {T.THICKNESS_GROUP} m){xcheck}", guids, t_conf),
        "holes": value({"count": len(holes), "area": float(sum(holes, 0.0))}, "m2", "interior rings of the largest union "
                       "polygon: count and total area", guids, base_conf),
    }
    if others:
        block["outlines_other"] = value([[list(c) for c in G.ccw(G.merge_collinear(list(p.exterior.coords)))]
                                         for p in others], "m", "exterior rings of the other union polygons",
                                        guids, base_conf)
    return block, SlabResult(main, others, ring, guids, base_conf, collapsed)
