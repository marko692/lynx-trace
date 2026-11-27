"""`lynxtrace compare A.json B.json --tolerance` (addendum 2, B4; QUESTIONS.md Q59).

Compares two results of the same model, for example from two operating systems. List items are
matched by GlobalId where one exists (storeys, columns, roof slabs, existing openings, columns
along a plane) and by position otherwise (façade segments by midpoint, façade planes by the
midpoint of their extent, other outlines by centroid), so list order never matters. Reported:
every difference above 1 mm, 0.01 degrees or 0.01 m², and every difference in a count, a label
(confidence, shape, relation, class, warning code) or a null. Method texts are not compared.
"""
from __future__ import annotations

import math

from shapely.geometry import LineString, Polygon

from .evaluate import _match

TOL_M, TOL_DEG, TOL_M2, TOL_LATLON, TOL_UNITLESS = 0.001, 0.01, 0.01, 1e-7, 1e-6
EPS = 1e-9


class Diff:
    def __init__(self):
        self.items: list[dict] = []

    def add(self, path, a, b, kind):
        self.items.append({"path": path, "a": a, "b": b, "kind": kind})

    # leaf comparisons ----------------------------------------------------------------
    def num(self, path, a, b, tol, kind="number"):
        if a is None or b is None:
            if (a is None) != (b is None):
                self.add(path, a, b, "null")
            return
        if isinstance(a, bool) or isinstance(b, bool) or tol == 0:
            if a != b:
                self.add(path, a, b, "count" if kind == "number" else kind)
            return
        d = abs(float(a) - float(b))
        if kind == "angle":
            d = abs((float(b) - float(a) + 180.0) % 360.0 - 180.0)
        if d > tol + EPS:
            self.add(path, a, b, kind)

    def label(self, path, a, b):
        if a != b:
            self.add(path, a, b, "null" if (a is None) != (b is None) else "label")

    def point(self, path, a, b, tol=TOL_M):
        if a is None or b is None:
            if (a is None) != (b is None):
                self.add(path, a, b, "null")
            return
        if math.dist(a[:2], b[:2]) > tol + EPS or (len(a) > 2 and len(b) > 2 and abs(a[2] - b[2]) > tol + EPS):
            self.add(path, a, b, "position")

    def ring(self, path, a, b):
        if a is None or b is None:
            if (a is None) != (b is None):
                self.add(path, a, b, "null")
            return
        if len(a) != len(b):
            self.add(path + ".vertices", len(a), len(b), "count")
        if len(a) >= 3 and len(b) >= 3:
            h = Polygon(a).exterior.hausdorff_distance(Polygon(b).exterior)
            if h > TOL_M + EPS:
                self.add(path, f"Hausdorff {h:.4f} m", "", "position")

    def idset(self, path, a, b):
        sa, sb = set(a or []), set(b or [])
        if sa != sb:
            self.add(path, sorted(sa - sb), sorted(sb - sa), "label")

    # value objects ------------------------------------------------------------------
    def vo(self, path, a, b, latlon=False):
        a, b = a or {}, b or {}
        va, vb = a.get("value"), b.get("value")
        if (va is None) != (vb is None):
            self.add(path, va, vb, "null")
            return
        self.label(path + ".confidence", a.get("confidence"), b.get("confidence"))
        self.idset(path + ".evidence", a.get("evidence"), b.get("evidence"))
        if va is None:
            return
        unit = a.get("unit")
        if isinstance(va, (int, float)) and not isinstance(va, bool):
            tol = TOL_LATLON if latlon else {"m": TOL_M, "m2": TOL_M2, "deg": TOL_DEG}.get(unit, 0)
            if unit == "1" and isinstance(va, float) and not float(va).is_integer():
                tol = TOL_UNITLESS
            self.num(path, va, vb, tol, "angle" if unit == "deg" else "number")
        elif isinstance(va, list) and va and isinstance(va[0], (int, float)):  # a unit vector
            ang = abs(math.degrees(math.atan2(va[0] * vb[1] - va[1] * vb[0], va[0] * vb[0] + va[1] * vb[1])))
            if ang > TOL_DEG + EPS:
                self.add(path, va, vb, "angle")
        elif isinstance(va, list) and va and isinstance(va[0], list) and va[0] and isinstance(va[0][0], (int, float)):
            self.ring(path, va, vb)  # a ring
        elif isinstance(va, list) and va and isinstance(va[0], list):  # rings of the 0.1 format: counts only
            self.num(path + ".count", len(va), len(vb or []), 0)
        elif isinstance(va, dict):
            self.dict_value(path, va, vb)
        elif isinstance(va, list) and va and isinstance(va[0], dict) and "ring" in va[0]:  # outlines_other
            self.others(path, va, vb)
        elif va != vb:
            self.add(path, va, vb, "label")

    def dict_value(self, path, a, b):
        for k in sorted(set(a) | set(b)):
            x, y = a.get(k), b.get(k)
            p = f"{path}.{k}"
            if k in ("count", "joints", "wall_gaps"):
                self.num(p, x, y, 0)
            elif k == "area":
                self.num(p, x, y, TOL_M2)
            elif k in ("rotation",):
                self.num(p, x, y, TOL_DEG, "angle")
            elif k == "scale":
                self.num(p, x, y, TOL_UNITLESS)
            elif k == "walls":
                self.idset(p, x, y)
            elif isinstance(x, (int, float)) or isinstance(y, (int, float)):
                self.num(p, x, y, TOL_M)
            else:
                self.label(p, x, y)

    def others(self, path, a, b):
        cen = lambda o: tuple(Polygon(o["ring"]).centroid.coords[0])
        a, b = a or [], b or []
        if len(a) != len(b):
            self.add(path + ".count", len(a), len(b), "count")
        m = _match(a, b, cen, cen)
        for i, x in enumerate(a):
            if i not in m:
                self.add(f"{path}[centroid {cen(x)[0]:.3f}, {cen(x)[1]:.3f}]", "present", None, "null")
                continue
            y = b[m[i]]
            q = f"{path}[centroid {cen(x)[0]:.3f}, {cen(x)[1]:.3f}]"
            self.num(q + ".area", x["area"], y["area"], TOL_M2)
            self.label(q + ".relation", x["relation"], y["relation"])
            self.ring(q + ".ring", x["ring"], y["ring"])
        for j, y in enumerate(b):
            if j not in m.values():
                self.add(f"{path}[centroid {cen(y)[0]:.3f}, {cen(y)[1]:.3f}]", None, "present", "null")


def _by_id(items, key="global_id"):
    return {it.get(key): it for it in items or []}


def _matched_by_id(d: Diff, path, a, b, fn, key="global_id"):
    ia, ib = _by_id(a, key), _by_id(b, key)
    for k in sorted(set(ia) | set(ib), key=str):
        if k not in ia or k not in ib:
            d.add(f"{path}[{k}]", "present" if k in ia else None, "present" if k in ib else None, "null")
            continue
        fn(f"{path}[{k}]", ia[k], ib[k])


def _matched_by_position(d: Diff, path, a, b, pos, fn):
    a, b = a or [], b or []
    m = _match(a, b, pos, pos)
    for i, x in enumerate(a):
        p = pos(x)
        if i not in m:
            d.add(f"{path}[at {p[0]:.3f}, {p[1]:.3f}]", "present", None, "null")
            continue
        fn(f"{path}[at {p[0]:.3f}, {p[1]:.3f}]", x, b[m[i]])
    for j, y in enumerate(b):
        if j not in m.values():
            p = pos(y)
            d.add(f"{path}[at {p[0]:.3f}, {p[1]:.3f}]", None, "present", "null")


def _segment(d: Diff, path, x, y):
    d.point(path + ".start", x["start"], y["start"])
    d.point(path + ".end", x["end"], y["end"])
    for k in ("length", "height", "offset_slab_to_wall"):
        d.num(f"{path}.{k}", x.get(k), y.get(k), TOL_M)
    d.num(path + ".azimuth", x.get("azimuth"), y.get("azimuth"), TOL_DEG, "angle")
    if x.get("wall_coverage") is not None and y.get("wall_coverage") is not None:  # as covered length
        if abs(x["wall_coverage"] - y["wall_coverage"]) * x["length"] > TOL_M + EPS:
            d.add(path + ".wall_coverage", x["wall_coverage"], y["wall_coverage"], "number")
    d.label(path + ".confidence", x.get("confidence"), y.get("confidence"))
    d.idset(path + ".evidence", x.get("evidence"), y.get("evidence"))
    d.idset(path + ".supporting_walls", x.get("supporting_walls"), y.get("supporting_walls"))
    ox, oy = x.get("opening") or {}, y.get("opening") or {}
    for k in ("clear_height", "floor_to_floor", "slab_top", "length"):
        d.num(f"{path}.opening.{k}", ox.get(k), oy.get(k), TOL_M)
    d.num(path + ".opening.area", ox.get("area"), oy.get("area"), TOL_M2)
    d.label(path + ".opening.confidence", ox.get("confidence"), oy.get("confidence"))

    def eo(p, a, b):
        d.point(p + ".center", a["center"], b["center"])
        for k in ("position", "width", "sill_height", "height"):
            d.num(f"{p}.{k}", a.get(k), b.get(k), TOL_M)
        d.label(p + ".confidence", a.get("confidence"), b.get("confidence"))
    _matched_by_id(d, path + ".existing_openings", x.get("existing_openings"), y.get("existing_openings"), eo)


def _column(d: Diff, path, x, y):
    d.point(path + ".position", x["position"], y["position"])
    for k in ("base_z", "top_z"):
        d.num(f"{path}.{k}", x.get(k), y.get(k), TOL_M)
    for i in (0, 1):
        d.num(f"{path}.section[{i}]", x["section"][i], y["section"][i], TOL_M)
    if x.get("fill_ratio") is not None and y.get("fill_ratio") is not None:  # as an area difference
        if abs(x["fill_ratio"] - y["fill_ratio"]) * x["section"][0] * x["section"][1] > TOL_M2 + EPS:
            d.add(path + ".fill_ratio", x["fill_ratio"], y["fill_ratio"], "number")
    d.num(path + ".lean", x.get("lean"), y.get("lean"), TOL_DEG, "angle")
    for k in ("shape", "inclined", "ifc_class", "confidence"):
        d.label(f"{path}.{k}", x.get(k), y.get(k))
    d.point(path + ".bottom_point", x.get("bottom_point"), y.get("bottom_point"))
    d.point(path + ".top_point", x.get("top_point"), y.get("top_point"))
    d.idset(path + ".spans_storeys", x.get("spans_storeys"), y.get("spans_storeys"))


def _plane(d: Diff, path, x, y):
    d.point(path + ".extent.start", x["extent"]["start"], y["extent"]["start"])
    d.point(path + ".extent.end", x["extent"]["end"], y["extent"]["end"])
    for k in ("length", "height"):
        d.num(f"{path}.{k}", x.get(k), y.get(k), TOL_M)
    d.num(path + ".area", x.get("area"), y.get("area"), TOL_M2)
    d.num(path + ".azimuth", x.get("azimuth"), y.get("azimuth"), TOL_DEG, "angle")
    d.num(path + ".segments", len(x["segments"]), len(y["segments"]), 0)
    for k in ("storey_levels", "bays"):
        xs, ys = x.get(k) or [], y.get(k) or []
        if len(xs) != len(ys):
            d.add(f"{path}.{k}", len(xs), len(ys), "count")
        else:
            for i, (u, v) in enumerate(zip(xs, ys)):
                d.num(f"{path}.{k}[{i}]", u, v, TOL_M)
    ca = {(c["global_id"], c.get("storey_index")): c for c in x.get("columns_along", [])}
    cb = {(c["global_id"], c.get("storey_index")): c for c in y.get("columns_along", [])}
    for k in sorted(set(ca) | set(cb), key=str):
        if k not in ca or k not in cb:
            d.add(f"{path}.columns_along[{k[0]}]", "present" if k in ca else None, "present" if k in cb else None, "null")
        else:
            d.num(f"{path}.columns_along[{k[0]}].distance", ca[k]["distance"], cb[k]["distance"], TOL_M)
    d.label(path + ".confidence", x.get("confidence"), y.get("confidence"))


def _storey(d: Diff, path, x, y):
    d.vo(path + ".elevation", x.get("elevation"), y.get("elevation"))
    d.vo(path + ".floor_to_floor", x.get("floor_to_floor"), y.get("floor_to_floor"))
    sx, sy = x.get("slab", {}), y.get("slab", {})
    for k in sorted(set(sx) | set(sy)):
        d.vo(f"{path}.slab.{k}", sx.get(k), sy.get(k))
    fx, fy = x.get("facade", {}), y.get("facade", {})
    for k in sorted(set(fx) | set(fy)):
        d.vo(f"{path}.facade.{k}", fx.get(k), fy.get(k))
    _matched_by_id(d, path + ".roof_slabs", x.get("roof_slabs"), y.get("roof_slabs"),
                   lambda p, a, b: d.ring(p + ".outline", a.get("outline"), b.get("outline")))
    mid = lambda s: ((s["start"][0] + s["end"][0]) / 2, (s["start"][1] + s["end"][1]) / 2)
    _matched_by_position(d, path + ".facade_segments", x.get("facade_segments"), y.get("facade_segments"), mid,
                         lambda p, a, b: _segment(d, p, a, b))
    _matched_by_id(d, path + ".columns", x.get("columns"), y.get("columns"), lambda p, a, b: _column(d, p, a, b))


def compare_tolerant(a: dict, b: dict) -> list[dict]:
    d = Diff()
    d.label("schema", a.get("schema"), b.get("schema"))
    for k in ("sha256", "ifc_schema"):
        d.label(f"source.{k}", a["source"].get(k), b["source"].get(k))
    d.vo("project.true_north", a["project"]["true_north"], b["project"]["true_north"])
    for k in ("latitude", "longitude"):
        d.vo(f"site.{k}", a["site"][k], b["site"][k], latlon=True)
    for k in ("elevation", "map_conversion"):
        d.vo(f"site.{k}", a["site"][k], b["site"][k])
    ba, bb = a["building"], b["building"]
    for k in ("height", "storey_count"):
        d.vo(f"building.{k}", ba[k], bb[k])
    for k in ("length", "width", "rotation"):
        d.vo(f"building.footprint.{k}", ba["footprint"][k], bb["footprint"][k])
    for k in ("total_length", "total_area"):
        d.vo(f"building.open_facade.{k}", ba.get("open_facade", {}).get(k), bb.get("open_facade", {}).get(k))
    pa, pb = ba.get("facade_planes", []), bb.get("facade_planes", [])
    if len(pa) != len(pb):
        d.add("building.facade_planes.count", len(pa), len(pb), "count")
    emid = lambda pl: ((pl["extent"]["start"][0] + pl["extent"]["end"][0]) / 2,
                       (pl["extent"]["start"][1] + pl["extent"]["end"][1]) / 2)
    _matched_by_position(d, "building.facade_planes", pa, pb, emid, lambda p, x, y: _plane(d, p, x, y))
    _matched_by_id(d, "storeys", a["storeys"], b["storeys"], lambda p, x, y: _storey(d, p, x, y))
    ea, eb = a["log"].get("element_counts", {}), b["log"].get("element_counts", {})
    for k in sorted(set(ea) | set(eb)):
        d.num(f"log.element_counts.{k}", ea.get(k, 0), eb.get(k, 0), 0)
    wa, wb = {}, {}
    for w in a["log"].get("warnings", []):
        wa[w["code"]] = wa.get(w["code"], 0) + 1
    for w in b["log"].get("warnings", []):
        wb[w["code"]] = wb.get(w["code"], 0) + 1
    for k in sorted(set(wa) | set(wb)):
        d.num(f"log.warnings.{k}", wa.get(k, 0), wb.get(k, 0), 0)
    return d.items


def to_markdown(items: list[dict], name_a: str, name_b: str) -> str:
    lines = [f"# Tolerant comparison: A = `{name_a}`, B = `{name_b}`", "",
             "Tolerances: 1 mm, 0.01 degrees, 0.01 m²; counts, labels and nulls must match exactly. "
             "List items are matched by GlobalId or position, so order does not matter.", "",
             f"**{len(items)} difference(s).**", ""]
    if items:
        lines += ["| Where | A | B | Kind |", "|---|---|---|---|"]
        for it in items:
            lines.append(f"| {it['path']} | {it['a']} | {it['b']} | {it['kind']} |")
    return "\n".join(lines) + "\n"
