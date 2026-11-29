"""Slab dimensions per storey (spec section 7.3)."""
from __future__ import annotations

from dataclasses import dataclass, field

import ifcopenshell.util.element
from shapely.geometry import Polygon

from . import confidence as C
from . import geometry as G
from . import plates
from . import tolerances as T
from .evidence import null, value
from .storeys import UNTYPED, slab_class, slab_type

# Quantity names checked in the buildingSMART templates shipped with IfcOpenShell (Q13).
QTO_NAMES = {
    "IFC4": ("Qto_SlabBaseQuantities", "Width", "GrossArea", "NetArea"),
    # IFC2x3 TC1, IfcSlab "Quantity Use Definition" (standards.buildingsmart.org, read 27 Nov 2026): the names are
    # NominalWidth, GrossArea and NetArea in an IfcElementQuantity whose name the page does not fix (Q13).
    "IFC2X3": (None, "NominalWidth", "GrossArea", "NetArea"),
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
    bridges: list = field(default_factory=list)  # [{"poly", "walls", "slabs"}] wall-gap bridges in the floor plate


def _qto(slab, schema):
    names = QTO_NAMES.get(schema) or (QTO_NAMES["IFC4"] if schema.startswith("IFC4") else None)
    if names is None:
        return None
    qsets = ifcopenshell.util.element.get_psets(slab, qtos_only=True)
    if names[0] is None:  # IFC2X3: any element quantity that holds the slab quantity names
        found = [(k, q) for k, q in sorted(qsets.items()) if any(n in q for n in names[1:])]
        if not found:
            return None
        qname, q = found[0]
    else:
        qname, q = names[0], qsets.get(names[0])
        if not q:
            return None
    return {"thickness": q.get(names[1]), "gross": q.get(names[2]), "net": q.get(names[3]), "name": qname}


def filter_holes(poly: Polygon):
    """Interior rings that are openings, and those too small to be (addendum 2, B3).
    Returns (kept areas, kept rings, ignored [(area, width)])."""
    kept, rings, ignored = [], [], []
    for ring in poly.interiors:
        hp = Polygon(ring)
        a = hp.area
        narrow = hp.buffer(-T.HOLE_MIN_WIDTH / 2, join_style="mitre").is_empty
        if a < T.HOLE_MIN_AREA or narrow:
            r = G.min_rect(hp)
            ignored.append((a, r.short if r else 0.0))
        else:
            kept.append(a)
            rings.append(ring)
    return kept, rings, ignored


def roof_slabs(ctx, st) -> list[dict]:
    """Roof slabs contained in the storey, listed so that nothing disappears silently (addendum 2, B1)."""
    out = []
    for e in ctx.elements["slab"]:
        if ctx.where.get(e.GlobalId) is not st or slab_class(e, ctx.inferred_roofs) != "roof":
            continue
        m = ctx.meshes.get(e.GlobalId)
        polys = G.plan_shape([m])[0] if m is not None and not m.empty else []
        ring = G.ccw(G.merge_collinear(list(polys[0].exterior.coords))) if polys else None
        item = {"global_id": e.GlobalId, "outline": [list(p) for p in ring] if ring else None}
        if e.GlobalId in ctx.inferred_roofs:
            item["inferred"] = True  # untyped, inclined top surface (addendum 2, B1 Should)
        out.append(item)
    out.sort(key=lambda r: (round(min(p[1] for p in r["outline"]), 3) if r["outline"] else 0.0,
                            round(min(p[0] for p in r["outline"]), 3) if r["outline"] else 0.0, r["global_id"]))
    return out


def storey_slab(ctx, st):
    log = ctx.log
    mine = [e for e in ctx.elements["slab"] if ctx.where.get(e.GlobalId) is st]
    classes = {e.GlobalId: slab_class(e, ctx.inferred_roofs) for e in mine}
    used = [e for e in mine if classes[e.GlobalId] == "floor"]
    nulls = lambda reason, ev: {k: null(reason, ev) for k in
                                ("outline", "area", "gross_area", "length", "width", "thickness", "holes")}
    if not used:
        if not mine:
            reason = "the storey contains no IfcSlab"
        elif any(c == "roof" for c in classes.values()):
            reason = "the storey contains only roof slabs"
        else:
            reason = "the storey contains only LANDING slabs"
        return nulls(reason, [st.guid] + [e.GlobalId for e in mine]), None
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
    inferred_here = [e.GlobalId for e in mine if e.GlobalId in ctx.inferred_roofs]
    if inferred_here:  # a roof slab inferred from geometry decides what the floor plate leaves out
        base_conf = C.worst(base_conf, C.TRIGGERS["class_inferred"])
    if untyped:
        log.warn("SLAB_UNTYPED", f"{len(untyped)} slab(s) in storey {st.name!r} have no predefined type or "
                 "NOTDEFINED; they are included.", [e.GlobalId for e in untyped])

    meshes = [ctx.meshes[g] for g in guids]
    polys, restored = G.plan_shape(meshes)
    if not polys:
        return nulls("the slab geometry projects to no area in plan", [st.guid] + guids), None
    if not restored:
        base_conf = C.worst(base_conf, C.TRIGGERS["geometry_repaired"])
        log.warn("SNAP_NOT_RESTORED", f"Storey {st.name!r}: restoring original vertices after the snap made the "
                 "outline invalid; the snapped outline is used.", guids)

    # one floor plate from slab elements (addendum 2, B2, as revised by addendum 3, C1 and C2)
    own = {g: G.plan_shape([ctx.meshes[g]])[0] for g in guids}
    f2f = st.f2f_vo.get("value")
    walls = plates.band_walls(ctx, st.elevation, st.elevation + f2f if (st.elevation is not None and f2f) else None)
    plate = plates.join([(g, q) for g in guids for q in own[g]], walls,
                        G.VertexIndex(G.plan_triangles(meshes).reshape(-1, 2)))
    if not plate.polygons:
        return nulls("the slab geometry projects to no area in plan", [st.guid] + guids), None
    main, others = plate.polygons[0], plate.polygons[1:]
    in_plate = set(plate.guids_of(plate.plate_group))
    all_guids, guids = guids, [g for g in guids if g in in_plate] or guids
    joints = [b for b in plate.bridges if b.kind == "joint" and b.poly.intersects(main)]
    wall_gaps = [b for b in plate.bridges if b.kind == "wall" and b.poly.intersects(main)]
    bridge_walls = sorted({g for b in wall_gaps for g in b.walls})
    if wall_gaps:
        base_conf = C.worst(base_conf, C.TRIGGERS["slabs_joined_across_wall"])
    unknown = [b for b in wall_gaps if b.unknown]
    if unknown:
        base_conf = C.worst(base_conf, C.TRIGGERS["ambiguous"])
        log.warn("SLAB_JOINED_UNKNOWN_WALL", f"Storey {st.name!r}: {len(unknown)} gap(s) between slabs were closed "
                 "across walls that have no IsExternal property, so it is unknown whether they separate inside "
                 "from outside.", sorted({g for b in unknown for g in b.walls}))
    bridges_ev = [{"poly": b.poly, "walls": b.walls,
                   "slabs": [g for g in all_guids if any(q.distance(b.poly) <= plates.TOUCH for q in own[g])]}
                  for b in wall_gaps]
    cuts = plate.cuts
    cut_walls = sorted({w for c in cuts for w in c.cut_walls})
    pconf = base_conf  # confidence of the outline and every value derived from it
    if plate.rival is not None:  # floor plates of comparable size (addendum 3, C2)
        pconf = C.worst(base_conf, C.TRIGGERS["ambiguous"])
        ga, gb = plate.groups[plate.plate_group], plate.groups[plate.rival]
        log.warn("PLATE_NOT_UNIQUE", f"Storey {st.name!r}: the floor slabs form two groups of comparable size, "
                 f"{ga.area:.2f} m2 and {gb.area:.2f} m2 ({gb.area / ga.area:.0%}); the first is the floor plate "
                 f"(the larger, or, within {T.PLATE_TIE_AREA} m2, the one whose centroid has the smaller x, then y). "
                 "The outline and the values derived from it are low confidence.",
                 plate.guids_of(plate.plate_group) + plate.guids_of(plate.rival))
    ring = G.merge_collinear(list(main.exterior.coords))
    ring, collapsed = G.collapse_short_edges(ring)
    ring = G.start_lowest(G.ccw(ring))
    if collapsed:
        log.warn("SHORT_EDGES_COLLAPSED", f"Storey {st.name!r}: {collapsed} outline edge(s) shorter than "
                 f"{T.MIN_FACADE_SEGMENT} m collapsed to their midpoint.", guids)
    if others:
        log.warn("SLAB_SEVERAL_POLYGONS", f"Storey {st.name!r}: after joining, the floor slabs form "
                 f"{len(plate.polygons)} separate polygons; the floor plate is the largest group, the others are "
                 "listed under outlines_other with the reason they were not joined.", all_guids)

    gross = Polygon(main.exterior).area
    holes, kept_rings, ignored = filter_holes(main)
    if ignored:
        log.warn("HOLE_IGNORED", f"Storey {st.name!r}: {len(ignored)} interior ring(s) too small to be openings "
                 f"(area below {T.HOLE_MIN_AREA} m2 or narrower than {T.HOLE_MIN_WIDTH} m) were filled into the net "
                 "area: " + ", ".join(f"{a:.6f} m2, {w:.4f} m wide" for a, w in ignored), guids)
    main = Polygon(main.exterior, kept_rings)
    net = gross - sum(holes)
    rect = G.min_rect(Polygon(ring))

    # thickness: area-weighted most common value on floor-plate slabs (Q15) and per-slab cross-check (Q14)
    per = []
    for g in guids:
        m = ctx.meshes[g]
        own_gross = sum(Polygon(p.exterior).area for p in own[g])
        own_net = sum(p.area for p in own[g])
        share = G.top_inclined_share(m, sum(p.area for p in own[g]), T.FLOOR_INCLINED_DEG)
        per.append({"guid": g, "t": m.zmax - m.zmin, "gross": own_gross, "net": own_net,
                    "inclined": share > T.INCLINED_SHARE, "share": share})
    # a floor slab whose top surface is inclined has no thickness: a vertical extent is not one (B1 Should, Q76)
    inclined = [d for d in per if d["inclined"]]
    flat = [d for d in per if not d["inclined"]]
    if inclined:
        log.warn("SLAB_INCLINED", f"Storey {st.name!r}: {len(inclined)} floor slab(s) have a top surface inclined by "
                 f"more than {T.FLOOR_INCLINED_DEG:g} degree over more than half of their plan area; their vertical "
                 "extent is not a thickness and is left out of the storey's thickness.", [d["guid"] for d in inclined])
    thickness, t_reason, best, second = None, None, None, 0.0
    if flat:
        groups: list[list[dict]] = []
        for p in sorted(flat, key=lambda d: (d["t"], d["guid"])):
            if groups and abs(p["t"] - groups[-1][0]["t"]) <= T.THICKNESS_GROUP:
                groups[-1].append(p)
            else:
                groups.append([p])
        ranked = sorted(groups, key=lambda gr: (-sum(d["gross"] for d in gr), gr[0]["t"]))
        best = ranked[0]
        second = sum(d["gross"] for d in ranked[1]) if len(ranked) > 1 else 0.0
        w = sum(d["gross"] for d in best)
        thickness = sum(d["t"] * d["gross"] for d in best) / w if w > 0 else best[0]["t"]
        u = sum(d["gross"] for d in inclined)
        if inclined and not w > second + u:
            thickness, t_reason = None, (
                f"{len(inclined)} floor slab(s) with a top surface inclined by more than {T.FLOOR_INCLINED_DEG:g} "
                f"degree ({u:.2f} m2) have no thickness, and their area could decide which thickness covers most of "
                "the storey's slab area")
    else:
        t_reason = (f"every floor slab of the storey has a top surface inclined by more than {T.FLOOR_INCLINED_DEG:g} "
                    "degree over more than half of its plan area; a vertical extent is not a thickness")
    t_all = [d["t"] for d in flat]
    if t_all and max(t_all) - min(t_all) > T.THICKNESS_SPREAD_WARN:
        log.warn("SLAB_THICKNESS_VARIES", f"Storey {st.name!r}: slab thicknesses differ by more than "
                 f"{T.THICKNESS_SPREAD_WARN * 1000:.0f} mm: " + ", ".join(f"{d['t']:.3f} m" for d in flat),
                 [d["guid"] for d in flat])

    t_conf, a_conf = base_conf, base_conf
    missing_qto_t, missing_qto_a, disagree_t, disagree_a = [], [], [], []
    for d in per:
        e = ctx.f.by_guid(d["guid"])
        q = _qto(e, ctx.f.schema)
        if q is None:
            missing_qto_t.append(d["guid"])
            missing_qto_a.append(d["guid"])
            continue
        if q["thickness"] is not None and not d["inclined"]:
            qt = float(q["thickness"]) * ctx.scale
            if abs(qt - d["t"]) > T.QTO_LENGTH_TOL:
                disagree_t.append((d["guid"], qt, d["t"]))
        elif q["thickness"] is None:
            missing_qto_t.append(d["guid"])
        has_area_qto = False
        for key in ("gross", "net"):
            if q[key] is not None:
                has_area_qto = True
                qa = float(q[key]) * ctx.area_scale
                ref = d[key]
                if ref > 0 and abs(qa - ref) / ref > T.QTO_AREA_REL_TOL:
                    disagree_a.append((d["guid"], key, qa, ref))
        if not has_area_qto:
            missing_qto_a.append(d["guid"])
    if missing_qto_t:
        t_conf = C.worst(t_conf, C.TRIGGERS["no_cross_check"])
    if missing_qto_a:
        a_conf = C.worst(a_conf, C.TRIGGERS["no_cross_check"])
    for g, qt, gt in disagree_t:
        log.warn("QTO_THICKNESS_DISAGREES", f"Slab thickness from geometry {gt:.3f} m, quantity set {qt:.3f} m.", [g])
    for g, key, qa, ref in disagree_a:
        log.warn("QTO_AREA_DISAGREES", f"Slab {key} area from geometry {ref:.2f} m2, quantity set {qa:.2f} m2.", [g])
    if disagree_t:
        t_conf = C.worst(t_conf, C.TRIGGERS["cross_check_disagrees"])
    if disagree_a:
        a_conf = C.worst(a_conf, C.TRIGGERS["cross_check_disagrees"])
    xcheck_a = ("; cross-checked against the slab quantity set" if not missing_qto_a else
                "; no quantity-set cross-check available for " + ("all slabs" if len(missing_qto_a) == len(per)
                                                                  else f"{len(missing_qto_a)} of {len(per)} slabs"))
    xcheck_t = ("; cross-checked against the slab quantity set" if not missing_qto_t else
                "; no quantity-set cross-check available for " + ("all slabs" if len(missing_qto_t) == len(per)
                                                                  else f"{len(missing_qto_t)} of {len(per)} slabs"))
    n = len(guids)
    joined_txt = ""
    if joints or wall_gaps:
        joined_txt = (f", joined across {len(joints)} joint(s) up to {T.SLAB_JOINT_MAX} m and {len(wall_gaps)} wall "
                      f"gap(s) up to {T.SLAB_WALL_GAP_MAX} m")
    union_txt = f"floor plate: union of the plan projections of {n} floor slab mesh{'es' if n > 1 else ''} (LANDING " \
                f"and roof slabs excluded), snapped to {T.SNAP} m before the union{joined_txt}"
    outline_vo = value([list(p) for p in ring], "m", f"exterior ring of the largest polygon of the {union_txt}; "
                       "counter-clockwise, collinear vertices merged", guids, pconf)
    a_conf = C.worst(a_conf, pconf)
    block = {
        "outline": outline_vo,
        "area": value(net, "m2", f"area inside the exterior ring minus the holes; {union_txt}{xcheck_a}", guids, a_conf),
        "gross_area": value(gross, "m2", f"area inside the exterior ring; {union_txt}{xcheck_a}", guids, a_conf),
        "length": (value(rect.long, "m", "long side of the minimum rotated rectangle of the outline", guids, pconf)
                   if rect else null("the outline has no area", guids)),
        "width": (value(rect.short, "m", "short side of the minimum rotated rectangle of the outline", guids, pconf)
                  if rect else null("the outline has no area", guids)),
        "thickness": (value(thickness, "m", "vertical extent of each slab mesh; area-weighted most common value "
                            f"(groups within {T.THICKNESS_GROUP} m){xcheck_t}" + (
                                f"; {len(inclined)} floor slab(s) with an inclined top surface left out, they cannot "
                                "change the result" if inclined else ""), guids,
                            C.worst(t_conf, C.TRIGGERS["class_inferred"]) if inclined else t_conf)
                      if thickness is not None else null(t_reason, guids)),
        "holes": value({"count": len(holes), "area": float(sum(holes, 0.0))}, "m2", "interior rings of the largest union "
                       f"polygon, without rings below {T.HOLE_MIN_AREA} m2 or narrower than {T.HOLE_MIN_WIDTH} m: count "
                       "and total area", guids, pconf),
    }
    block["joined"] = value(
        {"joints": len(joints), "wall_gaps": len(wall_gaps),
         "largest_gap": max((b.width for b in joints + wall_gaps), default=None), "walls": bridge_walls,
         "cut_at_external_walls": {"count": len(cuts), "walls": cut_walls}},
        "m", f"floor slabs joined into one floor plate: slabs that overlap or touch, joints up to {T.SLAB_JOINT_MAX} m "
        f"closed by a closing with mitre joins, and wall gaps up to {T.SLAB_WALL_GAP_MAX} m where wall footprints cover "
        f"at least {T.WALL_BRIDGE_MIN_COVER:.0%} of the gap; a connection is cut where at least half of its contact "
        f"zone lies within {T.WALL_SEARCH_DIST} m of walls with IsExternal TRUE and both slabs lie mostly outside "
        f"those walls grown by {T.EDGE_STRIP_MARGIN} m; largest_gap = width of the widest bridge; "
        "cut_at_external_walls = connections cut in this storey, with the walls",
        guids + bridge_walls + cut_walls, pconf)
    if others:
        items, ev_all, beyond = [], [], []
        for i, p in enumerate(others, start=1):
            rel, rel_walls = plates.relation(i, plate)
            slabs_here = [g for g in all_guids if any(q.intersection(p).area > 1e-6 for q in own[g])]
            ev = slabs_here + rel_walls
            ev_all += ev
            if rel == "beyond an external wall":
                beyond += [(g, sum(q.area for q in own[g])) for g in slabs_here]
            items.append({"ring": [list(c) for c in G.ccw(G.merge_collinear(list(p.exterior.coords)))],
                          "area": Polygon(p.exterior).area, "relation": rel, "evidence": ev or all_guids[:1]})
        block["outlines_other"] = value(items, "m", "polygons of the floor slabs that were not joined to the floor "
                                        "plate, with the reason (relation); area = area inside the ring",
                                        list(dict.fromkeys(ev_all)) or all_guids, pconf)
        beyond = list(dict.fromkeys(beyond))
        if beyond:
            log.warn("SLAB_BEYOND_EXTERNAL_WALL", f"Storey {st.name!r}: {len(beyond)} floor slab(s) beyond an external "
                     "wall are left out of the floor plate: " + ", ".join(f"{g} ({a:.2f} m2)" for g, a in beyond),
                     [g for g, _ in beyond] + cut_walls)
    return block, SlabResult(main, others, ring, guids, pconf, collapsed, bridges=bridges_ev)
