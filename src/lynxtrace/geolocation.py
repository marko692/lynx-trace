"""Site latitude, longitude, elevation and map conversion (spec section 7.7).

Grid north from a map conversion is not true north. Both are reported and never mixed.
"""
from __future__ import annotations

import math

import ifcopenshell.util.element

from . import confidence as C
from . import units
from .evidence import Log, null, value


def _angle(c, name, sid):
    if c is None:
        return None, f"IfcSite has no {name}"
    parts = [int(x) for x in c]
    signs = {(p > 0) - (p < 0) for p in parts if p != 0}
    if len(signs) > 1:
        return None, f"IfcSite {name} has parts with mixed signs {parts}; IFC requires one sign"
    return units.compound_to_degrees(parts), None


def site_location(site, scale: float, log: Log) -> dict:
    if site is None:
        reason = "the file has no IfcSite"
        return {"latitude": null(reason), "longitude": null(reason), "elevation": null(reason)}
    sid = site.GlobalId
    lat, lat_r = _angle(site.RefLatitude, "RefLatitude", sid)
    lon, lon_r = _angle(site.RefLongitude, "RefLongitude", sid)
    out = {}
    zero = (site.RefLatitude is not None and site.RefLongitude is not None
            and all(int(x) == 0 for x in site.RefLatitude) and all(int(x) == 0 for x in site.RefLongitude))
    if zero:
        reason = "RefLatitude and RefLongitude are both exactly 0, which is treated as not set"
        out["latitude"] = null(reason, [sid])
        out["longitude"] = null(reason, [sid])
        log.warn("GEO_ZERO", reason, [sid])
    else:
        out["latitude"] = (value(lat, "deg", "IfcSite.RefLatitude (compound degrees, minutes, seconds, millionths) "
                                 "to decimal degrees", [sid], C.HIGH) if lat is not None else null(lat_r, [sid]))
        out["longitude"] = (value(lon, "deg", "IfcSite.RefLongitude (compound) to decimal degrees", [sid], C.HIGH)
                            if lon is not None else null(lon_r, [sid]))
    if site.RefElevation is not None:
        out["elevation"] = value(float(site.RefElevation) * scale, "m", "IfcSite.RefElevation times the project "
                                 "length unit", [sid], C.HIGH)
    else:
        out["elevation"] = null("IfcSite has no RefElevation", [sid])
    return out


def map_conversion(f, project, context, scale: float, log: Log) -> dict:
    pid = project.GlobalId
    if f.schema == "IFC2X3":
        pset = ifcopenshell.util.element.get_pset(project, "ePSet_MapConversion")
        if not pset:
            return null("no ePSet_MapConversion on IfcProject (IFC2X3 convention of the buildingSMART "
                        "georeferencing guide)", [pid])
        crs = ifcopenshell.util.element.get_pset(project, "ePSet_ProjectedCRS") or {}
        raw = {k: pset.get(k) for k in ("Eastings", "Northings", "OrthogonalHeight", "XAxisAbscissa",
                                         "XAxisOrdinate", "Scale")}
        return _mc_value(raw, crs.get("Name"), scale, "ePSet_MapConversion and ePSet_ProjectedCRS on IfcProject",
                         [pid], "IfcProject.ePSet_MapConversion")
    ops = [o for o in f.by_type("IfcMapConversion")]
    if not ops:
        return null("no IfcMapConversion in the file", [pid])
    chosen = [o for o in ops if context is not None and o.SourceCRS == context] or ops
    if len(ops) > 1:
        log.warn("MAP_CONVERSION_MULTIPLE", f"{len(ops)} IfcMapConversion entities; the one on the main "
                 "context is used.", [pid])
    o = chosen[0]
    tgt = o.TargetCRS
    map_scale = units.named_unit_scale(getattr(tgt, "MapUnit", None)) if tgt is not None else None
    raw = {"Eastings": o.Eastings, "Northings": o.Northings, "OrthogonalHeight": o.OrthogonalHeight,
           "XAxisAbscissa": o.XAxisAbscissa, "XAxisOrdinate": o.XAxisOrdinate, "Scale": o.Scale}
    return _mc_value(raw, getattr(tgt, "Name", None), map_scale if map_scale else scale,
                     f"{o.is_a()} on the main context; lengths in "
                     f"{'IfcProjectedCRS.MapUnit' if map_scale else 'the project length unit (no MapUnit)'}",
                     [pid], f"{o.is_a()}(#{o.id()})")


def _mc_value(raw, crs_name, scale, source, evidence, path):
    missing = [k for k, v in raw.items() if v is None]
    v = {
        "eastings": float(raw["Eastings"]) * scale if raw["Eastings"] is not None else None,
        "northings": float(raw["Northings"]) * scale if raw["Northings"] is not None else None,
        "orthogonal_height": float(raw["OrthogonalHeight"]) * scale if raw["OrthogonalHeight"] is not None else None,
        "rotation": None,
        "scale": float(raw["Scale"]) if raw["Scale"] is not None else None,
        "crs": crs_name,
        "source": source,
    }
    if raw["XAxisAbscissa"] is not None and raw["XAxisOrdinate"] is not None:
        v["rotation"] = math.degrees(math.atan2(float(raw["XAxisOrdinate"]), float(raw["XAxisAbscissa"])))
    warnings = []
    if missing:
        warnings.append("absent and left null (no default applied): " + ", ".join(missing))
    conf = C.HIGH if not missing else C.MEDIUM
    return value(v, "m", "map conversion as written in the file. rotation = atan2(XAxisOrdinate, XAxisAbscissa), "
                 "anticlockwise, degrees: this is grid north, not true north", evidence, conf, path=path,
                 warnings=warnings or None)
