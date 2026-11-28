"""The extraction pipeline: one IFC file in, one result document out."""
from __future__ import annotations

import datetime as _dt
import platform
import time
from collections import Counter
from dataclasses import dataclass, field

import ifcopenshell
import ifcopenshell.util.element

from . import __version__, columns, facades, geolocation, geometry, io, orientation, output, planes, slabs, storeys, units
from .evidence import Log, null, value
from . import confidence as C


@dataclass
class Ctx:
    f: object
    source: io.Source
    log: Log
    scale: float
    area_scale: float
    project: object
    north: tuple
    meshes: dict = field(default_factory=dict)
    storeys: list = field(default_factory=list)
    where: dict = field(default_factory=dict)  # GlobalId -> StoreyInfo
    elements: dict = field(default_factory=dict)  # class group -> [entity]
    z_top: float | None = None
    inferred_roofs: dict = field(default_factory=dict)  # GlobalId -> inclined share (addendum 2, B1 Should)


def _parts(entities):
    out = []
    for e in entities:
        for p in ifcopenshell.util.element.get_parts(e) or []:
            out.append(p)
    return out


def _unique(seq):
    seen, out = set(), []
    for e in seq:
        if e.id() not in seen:
            seen.add(e.id())
            out.append(e)
    return out


def collect(f) -> dict:
    roofs = list(f.by_type("IfcRoof"))
    cws = list(f.by_type("IfcCurtainWall"))
    return {
        "slab": list(f.by_type("IfcSlab")),
        "roof": roofs,
        "roof_part": _parts(roofs),
        "wall": list(f.by_type("IfcWall")),
        "curtain_wall": cws,
        "curtain_wall_part": _parts(cws),
        "column": list(f.by_type("IfcColumn")),
        "proxy": list(f.by_type("IfcBuildingElementProxy")),
        "member": list(f.by_type("IfcMember")),
        "window": list(f.by_type("IfcWindow")),
        "door": list(f.by_type("IfcDoor")),
    }


def extract(path, deterministic: bool = False) -> tuple[dict, object]:
    """Return (result document, ifcopenshell file). Raises io.LynxError on bad input."""
    t = {}
    t0 = time.perf_counter()
    f, src = io.open_model(path)
    t["open"] = time.perf_counter() - t0
    log = Log()
    if src.best_effort:
        log.warn("SCHEMA_BEST_EFFORT", f"{src.schema} is read on a best-effort basis; v0.1 is defined for IFC2X3 "
                 "and IFC4.")
    project = f.by_type("IfcProject")[0]
    north, north_vo = orientation.true_north(f, project, log)
    ctx = Ctx(f=f, source=src, log=log, scale=units.length_scale(f), area_scale=units.area_scale(f),
              project=project, north=north)

    t1 = time.perf_counter()
    ctx.elements = collect(f)
    wanted = _unique([e for group in ctx.elements.values() for e in group])
    ctx.meshes = geometry.load_meshes(f, wanted)
    for e in wanted:
        if e.GlobalId not in ctx.meshes and e.Representation is not None:
            log.warn("GEOMETRY_FAILED", f"{e.is_a()} {e.Name!r}: no geometry could be produced.", [e.GlobalId])
    t["geometry"] = time.perf_counter() - t1

    t2 = time.perf_counter()
    ctx.storeys = storeys.build(f, ctx.scale, log)
    ctx.inferred_roofs = storeys.inferred_roofs(ctx.elements["slab"], ctx.meshes, log)
    ctx.where = storeys.assign(wanted, ctx.storeys, ctx.meshes, log)
    height_vo, ctx.z_top, z_top_guid = storeys.building_height(
        ctx.elements["slab"], ctx.elements["roof"] + ctx.elements["roof_part"], ctx.meshes, log,
        ctx.inferred_roofs)
    storeys.floor_to_floor(ctx.storeys, ctx.z_top, z_top_guid, log)
    t["storeys"] = time.perf_counter() - t2

    t3 = time.perf_counter()
    storey_docs, slab_results = [], {}
    for st in ctx.storeys:
        block, res = slabs.storey_slab(ctx, st)
        slab_results[st.guid] = res
        storey_docs.append({
            "index": st.index, "name": st.name, "global_id": st.guid,
            "elevation": st.elevation_vo, "floor_to_floor": st.f2f_vo,
            "slab": block, "roof_slabs": slabs.roof_slabs(ctx, st), "facade": {}, "facade_segments": [], "columns": [],
        })
    t["slabs"] = time.perf_counter() - t3

    t4 = time.perf_counter()
    for st, sd in zip(ctx.storeys, storey_docs):
        sd["facade_segments"] = facades.storey_segments(ctx, st, slab_results[st.guid])
    footprint = facades.footprint(ctx, slab_results)
    t["facades"] = time.perf_counter() - t4

    t5 = time.perf_counter()
    cols = columns.extract(ctx)
    for st, sd in zip(ctx.storeys, storey_docs):
        sd["columns"] = cols.get(st.guid, [])
    t["columns"] = time.perf_counter() - t5

    t6 = time.perf_counter()
    for st, sd in zip(ctx.storeys, storey_docs):
        sd["facade"] = facades.storey_totals(st, sd["facade_segments"], slab_results[st.guid])
        sd["facade"]["existing_openings"] = facades.opening_counts(ctx, st, sd["facade_segments"])
    facade_planes, open_facade = planes.build(ctx, storey_docs)
    t["planes"] = time.perf_counter() - t6

    with_slab = [st for st in ctx.storeys if slab_results.get(st.guid) is not None]
    if ctx.storeys:
        count_conf = C.worst(*(slab_results[st.guid].confidence for st in with_slab)) if with_slab else C.HIGH
        storey_count = value(len(with_slab), "1", "number of IfcBuildingStorey entities that contain at least one "
                             "floor slab (IfcSlab other than LANDING and roof slabs)", [st.guid for st in ctx.storeys], count_conf)
    else:
        storey_count = null("the file has no IfcBuildingStorey", [project.GlobalId])

    site = _site(f)
    loc = geolocation.site_location(site, ctx.scale, log)
    ctx_main, _ = orientation.main_context(f, project)
    mc = geolocation.map_conversion(f, project, ctx_main, ctx.scale, log)

    bld = f.by_type("IfcBuilding")
    doc = {
        "schema": output.SCHEMA_ID,
        "source": {
            "file": src.path.name, "sha256": src.sha256, "bytes": src.size, "ifc_schema": src.schema,
            "application": src.application, "application_details": src.details,
        },
        "project": {"name": project.Name, "global_id": project.GlobalId, "true_north": north_vo},
        "site": {"global_id": site.GlobalId if site else None, **loc, "map_conversion": mc},
        "building": {
            "global_id": bld[0].GlobalId if len(bld) == 1 else None,
            "height": height_vo, "storey_count": storey_count, "footprint": footprint,
            "open_facade": open_facade, "facade_planes": facade_planes,
        },
        "storeys": storey_docs,
        "log": {},
    }
    if len(bld) > 1:
        log.warn("MULTIPLE_BUILDINGS", f"The file has {len(bld)} IfcBuilding entities; v0.1 treats the model as "
                 "one building.", [b.GlobalId for b in bld])
    output.round_document(doc)
    counts = Counter(e.is_a() for e in f.by_type("IfcProduct"))
    t["total"] = time.perf_counter() - t0
    doc["log"] = {
        "lynxtrace_version": __version__,
        "ifcopenshell_version": ifcopenshell.version,
        "python_version": platform.python_version(),
        "deterministic": deterministic,
        "element_counts": dict(sorted(counts.items())),
        "warnings": log.warnings,
    }
    if not deterministic:
        doc["log"]["timings"] = {k: round(v, 4) for k, v in t.items()}
        doc["log"]["timestamp"] = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
    return doc, f


def _site(f):
    sites = f.by_type("IfcSite")
    if not sites:
        return None
    return sorted(sites, key=lambda s: (s.Decomposes == () if hasattr(s, "Decomposes") else True, s.GlobalId))[0]
