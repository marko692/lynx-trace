"""Storeys, element assignment, building height and floor-to-floor (spec sections 7.1 and 7.2)."""
from __future__ import annotations

from dataclasses import dataclass, field

import ifcopenshell.util.element
import ifcopenshell.util.placement

from . import confidence as C
from . import tolerances as T
from .evidence import Log, null, value

FLOOR_TYPES = ("FLOOR", "BASESLAB")
UNTYPED = (None, "", "NOTDEFINED")


@dataclass
class StoreyInfo:
    entity: object
    guid: str
    name: str | None
    elevation: float | None
    elevation_vo: dict
    placement_z: float | None
    index: int = 0
    elements: list = field(default_factory=list)


def placement_z(entity, scale: float) -> float | None:
    if entity.ObjectPlacement is None:
        return None
    try:
        m = ifcopenshell.util.placement.get_local_placement(entity.ObjectPlacement)
    except Exception:
        return None
    return float(m[2][3]) * scale


def build(f, scale: float, log: Log) -> list[StoreyInfo]:
    out = []
    for s in f.by_type("IfcBuildingStorey"):
        pz = placement_z(s, scale)
        if s.Elevation is not None:
            elev = float(s.Elevation) * scale
            vo = value(elev, "m", "IfcBuildingStorey.Elevation times the project length unit", [s.GlobalId], C.HIGH)
            if pz is not None and abs(elev - pz) > 0.001:
                log.warn("STOREY_ELEVATION_MISMATCH", f"Storey {s.Name!r}: Elevation attribute {elev:.3f} m differs "
                         f"from the Z of its placement {pz:.3f} m.", [s.GlobalId])
        elif pz is not None:
            elev = pz
            vo = value(elev, "m", "Elevation attribute empty; Z of the storey's placement in world coordinates",
                       [s.GlobalId], C.for_triggers(["attribute_replaced"]))
            log.warn("STOREY_ELEVATION_FROM_PLACEMENT", f"Storey {s.Name!r} has no Elevation; the Z of its "
                     "placement is used.", [s.GlobalId])
        else:
            elev = None
            vo = null("IfcBuildingStorey has neither an Elevation nor a placement", [s.GlobalId])
        out.append(StoreyInfo(s, s.GlobalId, s.Name, elev, vo, pz))
    out.sort(key=lambda st: (st.elevation is None, round(st.elevation, 3) if st.elevation is not None else 0.0,
                             st.name or "", st.guid))
    for i, st in enumerate(out, start=1):
        st.index = i
    return out


def container_storey(el):
    """The storey that contains an element, directly, through an aggregate, or through a space (Q7)."""
    c = ifcopenshell.util.element.get_container(el)
    seen = set()
    while c is not None and c.id() not in seen:
        seen.add(c.id())
        if c.is_a("IfcBuildingStorey"):
            return c
        if c.is_a("IfcSpace") or c.is_a("IfcSpatialZone"):
            parent = ifcopenshell.util.element.get_aggregate(c) or ifcopenshell.util.element.get_container(c)
            c = parent
            continue
        return None
    return None


def assign(elements, storeys: list[StoreyInfo], meshes: dict, log: Log) -> dict[str, StoreyInfo]:
    """Map GlobalId -> StoreyInfo for each element (spec 7.1, Q6)."""
    by_entity = {st.entity.id(): st for st in storeys}
    located = [st for st in storeys if st.elevation is not None]
    out: dict[str, StoreyInfo] = {}
    for el in elements:
        st_ent = container_storey(el)
        if st_ent is not None and st_ent.id() in by_entity:
            out[el.GlobalId] = by_entity[st_ent.id()]
            continue
        m = meshes.get(el.GlobalId)
        if m is None or m.empty:
            log.warn("ELEMENT_UNASSIGNED", f"{el.is_a()} has no storey container and no geometry; it is not "
                     "assigned to a storey.", [el.GlobalId])
            continue
        base = m.zmin
        cands = [st for st in located if st.elevation <= base + T.STOREY_ASSIGN_DIST]
        if not cands:
            log.warn("ELEMENT_UNASSIGNED", f"{el.is_a()} has no storey container and no storey lies at or below "
                     f"its base Z {base:.3f} m within {T.STOREY_ASSIGN_DIST} m.", [el.GlobalId])
            continue
        st = max(cands, key=lambda s: (s.elevation, s.index))
        out[el.GlobalId] = st
        log.warn("ELEMENT_ASSIGNED_BY_Z", f"{el.is_a()} has no storey container; assigned by its base Z "
                 f"{base:.3f} m to storey {st.name!r}.", [el.GlobalId, st.guid])
    return out


def slab_type(slab) -> str | None:
    try:
        t = ifcopenshell.util.element.get_predefined_type(slab)
    except Exception:
        t = getattr(slab, "PredefinedType", None)
    return t


def is_roof_part(slab) -> bool:
    """True when an IfcRoof is an aggregate ancestor of the slab (IfcRelAggregates), Q49."""
    agg = ifcopenshell.util.element.get_aggregate(slab)
    seen = set()
    while agg is not None and agg.id() not in seen:
        seen.add(agg.id())
        if agg.is_a("IfcRoof"):
            return True
        agg = ifcopenshell.util.element.get_aggregate(agg)
    return False


def slab_class(slab, inferred=frozenset()) -> str:
    """'landing', 'roof' or 'floor' (addendum 2, B1). A roof slab is typed ROOF, is a part of an IfcRoof, or is an
    untyped slab inferred to be a roof from its inclined top surface (GlobalId in `inferred`, B1 Should); a floor
    slab is any other IfcSlab except LANDING."""
    t = slab_type(slab)
    if t == "LANDING":
        return "landing"
    if t == "ROOF" or is_roof_part(slab) or slab.GlobalId in inferred:
        return "roof"
    return "floor"


def inferred_roofs(slabs, meshes: dict, log: Log) -> dict:
    """Untyped slabs (no type or NOTDEFINED) whose top surface is inclined by more than ROOF_INFER_DEG over more
    than INCLINED_SHARE of their plan area: {GlobalId: share}. They are treated as roof slabs with medium confidence
    and a SLAB_INFERRED_ROOF warning (addendum 2, B1 Should; Q75)."""
    from . import geometry as G
    out = {}
    for s in sorted(slabs, key=lambda e: e.GlobalId):
        if slab_type(s) not in UNTYPED or is_roof_part(s):
            continue
        m = meshes.get(s.GlobalId)
        if m is None or m.empty:
            continue
        share = G.top_inclined_share(m, G.plan_area(m), T.ROOF_INFER_DEG)
        if share > T.INCLINED_SHARE:
            out[s.GlobalId] = share
            log.warn("SLAB_INFERRED_ROOF", f"Slab {s.Name!r} has no predefined type and its top surface is inclined by "
                     f"more than {T.ROOF_INFER_DEG:g} degrees over {share:.0%} of its plan area; it is treated as a "
                     "roof slab.", [s.GlobalId])
    return out


def building_height(slabs, roofs, meshes: dict, log: Log, inferred=frozenset()):
    """Return (height value object, z_top, z_top element GlobalId) per spec 7.2 and Q8 to Q10."""
    top_cands = [(meshes[e.GlobalId].zmax, e) for e in list(slabs) + list(roofs)
                 if e.GlobalId in meshes and not meshes[e.GlobalId].empty]
    if not top_cands:
        return null("no IfcSlab or IfcRoof with geometry in the file"), None, None
    z_top, top_el = max(top_cands, key=lambda t: (t[0], t[1].GlobalId))
    typed, untyped = [], []
    for s in slabs:
        m = meshes.get(s.GlobalId)
        if m is None or m.empty:
            continue
        t = slab_type(s)
        if t in FLOOR_TYPES:
            typed.append((m.zmax, s))
        elif t in UNTYPED and slab_class(s, inferred) == "floor":
            untyped.append((m.zmax, s))
    if typed:
        z_base, base_el = min(typed, key=lambda t: (t[0], t[1].GlobalId))
        conf, how = C.HIGH, "top Z of the lowest IfcSlab of type FLOOR or BASESLAB"
    elif untyped:
        z_base, base_el = min(untyped, key=lambda t: (t[0], t[1].GlobalId))
        conf = C.for_triggers(["class_inferred"])
        how = ("top Z of the lowest IfcSlab with type missing or NOTDEFINED (no FLOOR or BASESLAB slab "
               "exists; QUESTIONS.md Q8)")
        log.warn("HEIGHT_BASE_UNTYPED", "No slab is typed FLOOR or BASESLAB; Z_base comes from an untyped slab.",
                 [base_el.GlobalId])
    else:
        return (null("no IfcSlab of type FLOOR or BASESLAB (or untyped) with geometry sets Z_base",
                     [top_el.GlobalId]), z_top, top_el.GlobalId)
    vo = value(z_top - z_base, "m", f"Z_top minus Z_base. Z_top: highest Z of the geometry of all IfcSlab and "
               f"IfcRoof elements ({top_el.is_a()}). Z_base: {how}", [top_el.GlobalId, base_el.GlobalId], conf)
    return vo, z_top, top_el.GlobalId


def floor_to_floor(storeys: list[StoreyInfo], z_top: float | None, z_top_guid: str | None, log: Log) -> None:
    """Set st.f2f_vo on each storey (spec 7.1, Q31)."""
    for i, st in enumerate(storeys):
        if st.elevation is None:
            st.f2f_vo = null("the storey has no elevation", [st.guid])
            continue
        if i + 1 < len(storeys) and storeys[i + 1].elevation is not None:
            nxt = storeys[i + 1]
            conf = C.worst(st.elevation_vo.get("confidence"), nxt.elevation_vo.get("confidence"))
            d = nxt.elevation - st.elevation
            if d <= 0:
                log.warn("STOREYS_SAME_ELEVATION", f"Storeys {st.name!r} and {nxt.name!r} have the same elevation.",
                         [st.guid, nxt.guid])
            st.f2f_vo = value(d, "m", "next storey's elevation minus this storey's elevation", [st.guid, nxt.guid],
                              conf)
            continue
        if z_top is None:
            st.f2f_vo = null("top storey: no IfcSlab or IfcRoof geometry gives the top of the building", [st.guid])
            continue
        d = z_top - st.elevation
        if d <= 0:
            st.f2f_vo = null(f"top storey: the highest roof or slab ({z_top:.3f} m) is not above this storey's "
                             f"elevation", [st.guid, z_top_guid])
            continue
        conf = st.elevation_vo.get("confidence")
        method = ("top storey: top of the highest roof or slab (Z of its geometry) minus this storey's elevation")
        if st.placement_z is not None and st.entity.Elevation is not None and abs(st.elevation - st.placement_z) > 0.001:
            conf = C.worst(conf, C.TRIGGERS["cross_check_disagrees"])
            method += "; the Elevation attribute disagrees with the storey placement, so geometry and attribute frames may differ"
        st.f2f_vo = value(d, "m", method, [st.guid, z_top_guid], conf)
