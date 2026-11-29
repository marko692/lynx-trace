"""Evaluation against ground truth (spec section 10).

This is the only lynxtrace module that reads ground-truth files (rule R8). The extractor
modules never import it.
"""
from __future__ import annotations

import csv
import json
import math
import statistics
from dataclasses import dataclass, field
from pathlib import Path

from . import tolerances as T
from .orientation import north_angle
from .scope import Scope

CLASSES = ("synthetic", "authored", "public", "public_heldout")
CLASS_LETTER = {"synthetic": "S", "authored": "A", "public": "P (development)", "public_heldout": "P (held-out)"}

# Synthetic tolerances (spec 9.1). EPS absorbs the six-decimal formatting of the ground truth.
TOL_LENGTH = T.EVAL_SYNTH_LENGTH
TOL_ANGLE = T.EVAL_SYNTH_ANGLE
TOL_AREA = T.EVAL_SYNTH_AREA
EPS = T.EVAL_EPS
MATCH_DIST = T.EVAL_MATCH_DIST


@dataclass(frozen=True)
class ToleranceProfile:
    length: float
    angle: float
    area: float

    def scaled(self, factor: float) -> "ToleranceProfile":
        return ToleranceProfile(self.length * factor, self.angle * factor, self.area * factor)


SYNTH_TOL = ToleranceProfile(T.EVAL_SYNTH_LENGTH, T.EVAL_SYNTH_ANGLE, T.EVAL_SYNTH_AREA)
HUMAN_TOL = ToleranceProfile(T.EVAL_HUMAN_LENGTH, T.EVAL_HUMAN_ANGLE, T.EVAL_HUMAN_AREA)


def profile_for_class(cls: str) -> ToleranceProfile:
    return SYNTH_TOL if cls == "synthetic" else HUMAN_TOL

KIND = {  # parameter -> kind of comparison
    "building.height": "length", "building.storey_count": "count",
    "building.footprint.length": "length", "building.footprint.width": "length",
    "building.footprint.rotation": "axis",
    "project.true_north.angle": "angle",
    "site.latitude": "latlon", "site.longitude": "latlon", "site.elevation": "length",
    "site.map_conversion.eastings": "length", "site.map_conversion.northings": "length",
    "site.map_conversion.orthogonal_height": "length", "site.map_conversion.rotation": "angle",
    "site.map_conversion.scale": "ratio", "site.map_conversion.crs": "text",
    "storey.elevation": "length", "storey.floor_to_floor": "length", "storey.roof_slabs.count": "count",
    "slab.area": "area", "slab.gross_area": "area", "slab.length": "length", "slab.width": "length",
    "slab.thickness": "length", "slab.holes.count": "count", "slab.holes.area": "area",
    "slab.joined.joints": "count", "slab.joined.wall_gaps": "count", "slab.joined.largest_gap": "length", "slab.joined.cut_at_external_walls": "count",
    "slab.outlines_other.count": "count", "slab.outline_other": "area", "slab.outline_other.relation": "text",
    "facade.segment": "segment", "facade.azimuth": "angle", "facade.height": "length",
    "facade.wall_coverage": "coverage", "facade.offset": "length",
    "facade.opening_height": "length", "facade.total_length": "length", "facade.total_opening_area": "area",
    "facade.plane": "plane", "facade.plane.length": "length",
    "facade.existing_opening": "length", "facade.existing_opening.position": "length",
    "facade.existing_opening.sill": "length", "facade.existing_opening.height": "length",
    "building.open_facade.total_length": "length", "building.open_facade.total_area": "area",
    "facade.total_length (derived)": "length", "facade.total_opening_area (derived)": "area",
    "building.open_facade.total_length (derived)": "length", "building.open_facade.total_area (derived)": "area",
    "column": "position", "column.base_z": "length", "column.top_z": "length",
    "column.section.0": "length", "column.section.1": "length", "column.shape": "text",
    "column.spans_storeys": "count", "column.inclined.bottom": "point", "column.inclined.top": "point",
}
GROUP = {  # parameter prefix -> report group
    "building": "building", "project": "building", "site": "site", "storey": "storey", "slab": "slab",
    "facade": "facade", "column": "column",
}
SCALAR_FACADE = ("facade.total_length", "facade.total_opening_area")  # per storey, no coordinates
PLANE_PARAMS = ("facade.plane", "facade.plane.length")


def group_of(parameter: str) -> str:
    if parameter in PLANE_PARAMS:
        return "plane"
    if parameter.startswith("building.open_facade"):
        return "plane"
    return GROUP[parameter.split(".")[0]]
REQUIRED_SELF_DECLARED = [  # required values for the self-declared completeness (spec 10)
    ("building", "open_facade", "total_length"), ("building", "open_facade", "total_area"),
    ("building", "height"), ("building", "storey_count"), ("building", "footprint", "length"),
    ("building", "footprint", "width"), ("building", "footprint", "rotation"), ("project", "true_north"),
    ("site", "latitude"), ("site", "longitude"), ("site", "elevation"),
]
REQUIRED_PER_STOREY = [("elevation",), ("floor_to_floor",), ("slab", "outline"), ("slab", "area"),
                       ("slab", "gross_area"), ("slab", "length"), ("slab", "width"), ("slab", "thickness"),
                       ("slab", "holes"), ("facade", "total_length"), ("facade", "total_opening_area")]


@dataclass
class Check:
    parameter: str
    storey: str
    key: str
    expected: object
    actual: object
    deviation: float | None  # mm for lengths and positions, degrees for angles, m2 for areas
    dev_unit: str
    passed: bool
    cause: str = ""
    extra_result: bool = False


def read_ground_truth(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh) if r.get("parameter")]


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _get(doc, *path):
    node = doc
    for p in path:
        if node is None:
            return None
        node = node.get(p) if isinstance(node, dict) else None
    return node


def _vo(vo):
    if vo is None:
        return None
    return vo.get("value")


def scalar_value(doc: dict, parameter: str, storey: str):
    """Value in the result for a non-positional parameter, or None."""
    b = doc.get("building", {})
    if parameter == "building.height":
        return _vo(b.get("height"))
    if parameter == "building.storey_count":
        return _vo(b.get("storey_count"))
    if parameter.startswith("building.footprint."):
        return _vo(_get(b, "footprint", parameter.split(".")[-1]))
    if parameter.startswith("building.open_facade."):
        return _vo(_get(b, "open_facade", parameter.split(".")[-1]))
    if parameter == "project.true_north.angle":
        v = _vo(_get(doc, "project", "true_north"))
        return None if v is None else north_angle(v)
    if parameter in ("site.latitude", "site.longitude", "site.elevation"):
        return _vo(_get(doc, "site", parameter.split(".")[1]))
    if parameter.startswith("site.map_conversion."):
        v = _vo(_get(doc, "site", "map_conversion"))
        return None if v is None else v.get(parameter.split(".")[-1])
    st = _storey(doc, storey)
    if st is None:
        return None
    if parameter == "storey.elevation":
        return _vo(st.get("elevation"))
    if parameter == "storey.floor_to_floor":
        return _vo(st.get("floor_to_floor"))
    if parameter == "storey.roof_slabs.count":
        return len(st["roof_slabs"]) if "roof_slabs" in st else None
    if parameter in SCALAR_FACADE:
        return _vo(_get(st, "facade", parameter.split(".")[-1]))
    sl = st.get("slab", {})
    if parameter in ("slab.area", "slab.gross_area", "slab.length", "slab.width", "slab.thickness"):
        return _vo(sl.get(parameter.split(".")[1]))
    if parameter in ("slab.holes.count", "slab.holes.area"):
        v = _vo(sl.get("holes"))
        return None if v is None else v.get(parameter.split(".")[-1])
    if parameter.startswith("slab.joined."):
        v = _vo(sl.get("joined"))
        x = None if v is None else v.get(parameter.split(".")[-1])
        return x.get("count") if isinstance(x, dict) else x  # cut_at_external_walls: {"count", "walls"}
    if parameter == "slab.outlines_other.count":
        if _vo(sl.get("outline")) is None:
            return None
        return len(_vo(sl.get("outlines_other")) or [])
    return None


def _storey(doc, storey):
    try:
        i = int(storey)
    except (TypeError, ValueError):
        return None
    for st in doc.get("storeys", []):
        if st.get("index") == i:
            return st
    sts = doc.get("storeys", [])
    return sts[i - 1] if 0 < i <= len(sts) else None


def _tol(ts) -> ToleranceProfile:
    if isinstance(ts, ToleranceProfile):
        return ts
    return SYNTH_TOL.scaled(float(ts))


def _compare_number(kind, expected, actual, tolerance_scale=1.0, length=None):
    """Return (deviation, unit, passed)."""
    tol = _tol(tolerance_scale)
    if kind == "length":
        d = abs(actual - expected)
        return d * 1000.0, "mm", d <= tol.length + EPS
    if kind == "area":
        d = abs(actual - expected)
        return d, "m2", d <= tol.area + EPS
    if kind == "angle":
        d = abs((actual - expected + 180.0) % 360.0 - 180.0)
        return d, "deg", d <= tol.angle + EPS
    if kind == "axis":
        d = abs((actual - expected + 90.0) % 180.0 - 90.0)
        return d, "deg", d <= tol.angle + EPS
    if kind == "latlon":
        d = abs(actual - expected)
        return d, "deg", d <= T.EVAL_LATLON_DEG + EPS
    if kind == "count":
        d = abs(actual - expected)
        return d, "", d == 0
    if kind == "ratio":
        d = abs(actual - expected)
        return d, "", d <= T.EVAL_RATIO
    if kind == "coverage":
        # a coverage ratio is checked as the covered length
        d = abs(actual - expected) * (length or 1.0)
        return d * 1000.0, "mm", d <= tol.length + EPS
    raise ValueError(kind)


def _match(gt_items, res_items, key_gt, key_res):
    """Greedy nearest-first matching within MATCH_DIST. Returns dict gt_index -> res_index."""
    pairs = []
    for i, g in enumerate(gt_items):
        gx, gy = key_gt(g)
        for j, r in enumerate(res_items):
            rx, ry = key_res(r)
            d = math.hypot(gx - rx, gy - ry)
            if d <= MATCH_DIST:
                pairs.append((d, i, j))
    pairs.sort()
    used_g, used_r, out = set(), set(), {}
    for d, i, j in pairs:
        if i in used_g or j in used_r:
            continue
        used_g.add(i)
        used_r.add(j)
        out[i] = j
    return out


def compare(doc: dict, rows: list[dict], tolerance_scale: float = 1.0, scope: Scope | None = None) -> tuple[list[Check], dict]:
    """Compare one result document with its ground-truth rows. Returns (checks, info).

    With a declared scope (addendum 2, B5) rows outside it are rejected and not evaluated, unmatched
    extractor items count only inside it, and totals are derived from the human's own rows where the
    scope covers every segment involved. Without one (scope None) the scope is inferred from the rows,
    as in v0.1."""
    rejected = []
    if scope is not None:
        rejected = [r for r in rows if not scope.row_in(r)]
        rows = [r for r in rows if scope.row_in(r)]
    checks: list[Check] = []
    seg_rows: dict[str, dict[tuple, list]] = {}
    col_rows: dict[str, dict[tuple, list]] = {}
    plane_rows: dict[tuple, list] = {}
    eo_rows: dict[str, dict[tuple, list]] = {}
    oo_rows: dict[str, dict[tuple, list]] = {}
    for r in rows:
        p = r["parameter"]
        if p in PLANE_PARAMS:
            plane_rows.setdefault(tuple(_f(r[k]) for k in ("x1", "y1", "x2", "y2")), []).append(r)
            continue
        if p.startswith("facade.existing_opening"):
            eo_rows.setdefault(r["storey"], {}).setdefault((_f(r["x1"]), _f(r["y1"])), []).append(r)
            continue
        if p.startswith("slab.outline_other"):
            oo_rows.setdefault(r["storey"], {}).setdefault((_f(r["x1"]), _f(r["y1"])), []).append(r)
            continue
        if p.startswith("facade.") and p not in SCALAR_FACADE:
            seg_rows.setdefault(r["storey"], {}).setdefault(
                tuple(_f(r[k]) for k in ("x1", "y1", "x2", "y2")), []).append(r)
            continue
        if p == "column" or p.startswith("column."):
            col_rows.setdefault(r["storey"], {}).setdefault((_f(r["x1"]), _f(r["y1"])), []).append(r)
            continue
        checks.append(_check_scalar(doc, r, tolerance_scale))

    unmatched = {"gt_segments": 0, "result_segments": 0, "gt_columns": 0, "result_columns": 0, "gt_planes": 0,
                 "result_planes": 0, "rejected": rejected, "not_evaluated": [],
                 "practice": [r for r in rows if (r.get("note") or "").strip().upper().startswith("PRACTICE:")]}
    strict = scope is not None
    seg_storey_set = {str(st.get("index")) for st in doc.get("storeys", [])
                      if (scope.segment_storey(str(st.get("index"))) if strict else str(st.get("index")) in seg_rows)}
    if plane_rows or (strict and scope.planes != "none"):
        planes = doc.get("building", {}).get("facade_planes", [])
        gpl = list(plane_rows.items())
        mid = lambda e: ((e["start"][0] + e["end"][0]) / 2, (e["start"][1] + e["end"][1]) / 2)
        m = _match(gpl, planes, lambda g: ((g[0][0] + g[0][2]) / 2, (g[0][1] + g[0][3]) / 2),
                   lambda pl: mid(pl["extent"]))
        for i, (key, grs) in enumerate(gpl):
            pl = planes[m[i]] if i in m else None
            for r in grs:
                checks.append(_check_plane(r, key, pl, tolerance_scale))
        unmatched["gt_planes"] = len(gpl) - len(m)
        extra = [pl for j, pl in enumerate(planes) if j not in set(m.values())]
        if strict and scope.planes == "containing":
            extra = [pl for pl in extra if any(str(r["storey_index"]) in seg_storey_set for r in pl["segments"])]
        unmatched["result_planes"] = len(extra)
        for pl in extra:
            e = pl["extent"]
            checks.append(Check("facade.plane", "", f"({e['start'][0]:.3f}, {e['start'][1]:.3f})-({e['end'][0]:.3f}, "
                                f"{e['end'][1]:.3f})", None, pl["height"], None, "", False,
                                "plane in the result has no ground-truth plane within 0.5 m", extra_result=True))
    for sk, groups in sorted(oo_rows.items()):
        st = _storey(doc, sk)
        items = (_vo((st or {}).get("slab", {}).get("outlines_other")) or []) if st else []
        cents = [_centroid(o["ring"]) for o in items]
        gl = list(groups.items())
        m = _match(gl, list(range(len(items))), lambda g: g[0], lambda j: cents[j])
        for i, (key, grs) in enumerate(gl):
            o = items[m[i]] if i in m else None
            for r in grs:
                k = f"({key[0]:.3f}, {key[1]:.3f})"
                if o is None:
                    checks.append(Check(r["parameter"], sk, k, _expected(r), None, None, "", False,
                                        "no other outline in the result within 0.5 m of the centroid"))
                    continue
                act = o["area"] if r["parameter"] == "slab.outline_other" else o["relation"]
                checks.append(_judge(r["parameter"], sk, k, KIND[r["parameter"]], _expected(r), act, tolerance_scale))
    eo_keys = sorted(set(eo_rows) | ({str(st.get("index")) for st in doc.get("storeys", [])}
                                     if strict and scope.openings != "none" else set()))
    for sk in eo_keys:
        groups = eo_rows.get(sk, {})
        st = _storey(doc, sk)
        eos = [o for s in (st.get("facade_segments", []) if st else []) for o in s.get("existing_openings", [])]
        if strict:
            eos = [o for o in eos if scope.opening_in(sk, o["center"][0], o["center"][1])]
        gl = list(groups.items())
        m = _match(gl, eos, lambda g: g[0], lambda o: tuple(o["center"]))
        for i, (key, grs) in enumerate(gl):
            o = eos[m[i]] if i in m else None
            for r in grs:
                checks.append(_check_existing_opening(r, key, o, tolerance_scale))
        for j, o in enumerate(eos):
            if j not in set(m.values()):
                checks.append(Check("facade.existing_opening", sk, f"({o['center'][0]:.3f}, {o['center'][1]:.3f})",
                                    None, o["width"], None, "", False,
                                    "opening in the result has no ground-truth opening within 0.5 m", extra_result=True))
    storey_keys = sorted(set(seg_rows) | set(col_rows) | {str(s.get("index")) for s in doc.get("storeys", [])},
                         key=lambda s: int(s) if s.isdigit() else 0)
    for sk in storey_keys:
        st = _storey(doc, sk)
        segs = st.get("facade_segments", []) if st else []
        gsegs = list(seg_rows.get(sk, {}).items())
        if gsegs or segs:
            m = _match(gsegs, segs, lambda g: ((g[0][0] + g[0][2]) / 2, (g[0][1] + g[0][3]) / 2),
                       lambda s: ((s["start"][0] + s["end"][0]) / 2, (s["start"][1] + s["end"][1]) / 2))
            for i, (key, grs) in enumerate(gsegs):
                seg = segs[m[i]] if i in m else None
                for r in grs:
                    checks.append(_check_segment(r, key, seg, tolerance_scale))
            unmatched["gt_segments"] += len(gsegs) - len(m)
            extra = [s for j, s in enumerate(segs) if j not in set(m.values())]
            count_extra = (sk in seg_storey_set) if strict else bool(gsegs)
            unmatched["result_segments"] += len(extra) if count_extra else 0
            if count_extra:
                for s in extra:
                    checks.append(Check("facade.segment", sk, _seg_key(s), None, s["length"], None, "", False,
                                        "segment in the result has no ground-truth segment within 0.5 m",
                                        extra_result=True))
        cols = st.get("columns", []) if st else []
        gcols = list(col_rows.get(sk, {}).items())
        if gcols or cols:
            m = _match(gcols, cols, lambda g: g[0], lambda c: tuple(c["position"]))
            for i, (key, grs) in enumerate(gcols):
                col = cols[m[i]] if i in m else None
                for r in grs:
                    checks.append(_check_column(r, key, col, tolerance_scale))
            unmatched["gt_columns"] += len(gcols) - len(m)
            extra = [c for j, c in enumerate(cols) if j not in set(m.values())]
            if (scope.columns if strict else (gcols or col_rows)):
                unmatched["result_columns"] += len(extra)
                for c in extra:
                    checks.append(Check("column", sk, f"({c['position'][0]:.3f}, {c['position'][1]:.3f})", None,
                                        c["position"], None, "", False,
                                        "column in the result has no ground-truth column within 0.5 m",
                                        extra_result=True))
    _derived_totals(doc, seg_rows, plane_rows, scope, checks, unmatched, tolerance_scale)
    return checks, unmatched


def _derived_totals(doc, seg_rows, plane_rows, scope, checks, info, ts):
    """Totals summed from the human's own rows, where the scope covers every segment involved (B5, Q65)."""
    def val(grs, name):
        for r in grs:
            if r["parameter"] == name and r["value"] not in ("", "null"):
                return _f(r["value"])
        return None

    for sk, groups in sorted(seg_rows.items()):
        st = _storey(doc, sk)
        if st is None:
            continue
        if scope is not None and not scope.segment_storey(sk):
            continue
        lengths = [val(g, "facade.segment") for g in groups.values()]
        if lengths and all(v is not None for v in lengths):
            n = len(lengths)
            checks.append(_judge("facade.total_length (derived)", sk, "", "length", sum(lengths),
                                 _vo(_get(st, "facade", "total_length")), _tol(ts).scaled(n)))
            heights = [val(g, "facade.opening_height") for g in groups.values()]
            if all(h is not None for h in heights):
                checks.append(_judge("facade.total_opening_area (derived)", sk, "", "area",
                                     sum(L * h for L, h in zip(lengths, heights)),
                                     _vo(_get(st, "facade", "total_opening_area")), _tol(ts).scaled(n)))
            else:
                info["not_evaluated"].append(f"facade.total_opening_area of storey {sk}: an opening height is missing")
    b = doc.get("building", {})
    if scope is None or scope.planes != "all":
        info["not_evaluated"].append("building.open_facade.total_length: the scope does not cover every façade plane")
    elif plane_rows:
        lengths = [val(g, "facade.plane.length") for g in plane_rows.values()]
        if all(v is not None for v in lengths):
            checks.append(_judge("building.open_facade.total_length (derived)", "", "", "length", sum(lengths),
                                 _vo(_get(b, "open_facade", "total_length")), _tol(ts).scaled(len(lengths))))
    if scope is None or scope.segments != "all":
        info["not_evaluated"].append("building.open_facade.total_area: the scope does not cover every façade segment")
    elif seg_rows:
        terms = []
        for groups in seg_rows.values():
            for g in groups.values():
                L, h = val(g, "facade.segment"), val(g, "facade.height")
                terms.append(None if L is None or h is None else L * h)
        if all(t is not None for t in terms):
            checks.append(_judge("building.open_facade.total_area (derived)", "", "", "area", sum(terms),
                                 _vo(_get(b, "open_facade", "total_area")), _tol(ts).scaled(len(terms))))


def _centroid(ring):
    a = cx = cy = 0.0
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        f = x1 * y2 - x2 * y1
        a += f
        cx += (x1 + x2) * f
        cy += (y1 + y2) * f
    return (cx / (3 * a), cy / (3 * a)) if a else (ring[0][0], ring[0][1])


def _seg_key(s):
    return f"({s['start'][0]:.3f}, {s['start'][1]:.3f})-({s['end'][0]:.3f}, {s['end'][1]:.3f})"


def _expected(r):
    v = r["value"]
    if v == "null":
        return "null"
    kind = KIND.get(r["parameter"], "length")
    if kind == "text":
        return v
    return _f(v)


def _check_scalar(doc, r, ts) -> Check:
    p, sk = r["parameter"], r["storey"]
    kind = KIND.get(p)
    exp = _expected(r)
    act = scalar_value(doc, p, sk)
    if kind is None:
        return Check(p, sk, "", exp, act, None, "", False, f"unknown parameter {p!r} in ground truth")
    return _judge(p, sk, "", kind, exp, act, ts)


def _judge(p, sk, key, kind, exp, act, ts, length=None) -> Check:
    if exp == "null":
        ok = act is None
        return Check(p, sk, key, "null", act, None, "", ok, "" if ok else "a value was returned where null is expected")
    if act is None:
        return Check(p, sk, key, exp, None, None, "", False, "no value in the result (null or missing)")
    if exp is None:
        return Check(p, sk, key, None, act, None, "", False, "ground-truth value is empty")
    if kind == "text":
        ok = str(act) == str(exp)
        return Check(p, sk, key, exp, act, None, "", ok, "" if ok else "different text")
    dev, unit, ok = _compare_number(kind, float(exp), float(act), ts, length)
    return Check(p, sk, key, exp, act, dev, unit, ok, "" if ok else f"outside tolerance ({dev:.4g} {unit})")


def _check_segment(r, key, seg, ts) -> Check:
    p, sk = r["parameter"], r["storey"]
    k = f"({key[0]:.3f}, {key[1]:.3f})-({key[2]:.3f}, {key[3]:.3f})"
    if seg is None:
        return Check(p, sk, k, _expected(r), None, None, "", False, "no result segment within 0.5 m of the midpoint")
    exp = _expected(r)
    L = math.hypot(key[2] - key[0], key[3] - key[1])
    if p == "facade.segment":
        # length, and the position of both end points
        d_len = abs(seg["length"] - exp) if exp not in (None, "null") else None
        d_pos = max(math.hypot(seg["start"][0] - key[0], seg["start"][1] - key[1]),
                    math.hypot(seg["end"][0] - key[2], seg["end"][1] - key[3]))
        dev = max(d_len or 0.0, d_pos)
        ok = dev <= _tol(ts).length + EPS
        cause = "" if ok else (f"end point off by {d_pos * 1000:.2f} mm" if d_pos > (d_len or 0) else
                               f"length off by {d_len * 1000:.2f} mm")
        return Check(p, sk, k, exp, seg["length"], dev * 1000.0, "mm", ok, cause)
    act = {"facade.azimuth": seg.get("azimuth"), "facade.height": seg.get("height"),
           "facade.wall_coverage": seg.get("wall_coverage"), "facade.offset": seg.get("offset_slab_to_wall"),
           "facade.opening_height": (seg.get("opening") or {}).get("clear_height")}[p]
    return _judge(p, sk, k, KIND[p], exp, act, ts, L)


def _check_existing_opening(r, key, o, ts) -> Check:
    p, sk = r["parameter"], r["storey"]
    k = f"({key[0]:.3f}, {key[1]:.3f})"
    exp = _expected(r)
    if o is None:
        return Check(p, sk, k, exp, None, None, "", False, "no result opening within 0.5 m")
    act = {"facade.existing_opening": o.get("width"), "facade.existing_opening.position": o.get("position"),
           "facade.existing_opening.sill": o.get("sill_height"), "facade.existing_opening.height": o.get("height")}[p]
    if p == "facade.existing_opening":
        d = math.hypot(o["center"][0] - key[0], o["center"][1] - key[1])
        c = _judge(p, sk, k, "length", exp, act, ts)
        if d > _tol(ts).length + EPS:
            return Check(p, sk, k, exp, act, d * 1000.0, "mm", False, f"centre off by {d * 1000:.2f} mm")
        return c
    return _judge(p, sk, k, "length", exp, act, ts)


def _check_plane(r, key, pl, ts) -> Check:
    p = r["parameter"]
    k = f"({key[0]:.3f}, {key[1]:.3f})-({key[2]:.3f}, {key[3]:.3f})"
    exp = _expected(r)
    if pl is None:
        return Check(p, "", k, exp, None, None, "", False, "no result plane within 0.5 m of the midpoint")
    if p == "facade.plane.length":
        return _judge(p, "", k, "length", exp, pl.get("length"), ts)
    # plane: the end points of the plan extent, and the height as value
    e = pl["extent"]
    d_pos = max(math.hypot(e["start"][0] - key[0], e["start"][1] - key[1]),
                math.hypot(e["end"][0] - key[2], e["end"][1] - key[3]))
    if pl.get("height") is None:
        return Check(p, "", k, exp, None, d_pos * 1000.0, "mm", False, "the plane has no height (null)")
    d_h = abs(pl["height"] - exp) if exp not in (None, "null") else 0.0
    dev = max(d_pos, d_h)
    ok = dev <= _tol(ts).length + EPS
    cause = "" if ok else (f"extent end point off by {d_pos * 1000:.2f} mm" if d_pos >= d_h else
                           f"height off by {d_h * 1000:.2f} mm")
    return Check(p, "", k, exp, pl["height"], dev * 1000.0, "mm", ok, cause)


def _check_column(r, key, col, ts) -> Check:
    p, sk = r["parameter"], r["storey"]
    k = f"({key[0]:.3f}, {key[1]:.3f})"
    exp = _expected(r)
    if col is None:
        return Check(p, sk, k, exp, None, None, "", False, "no result column within 0.5 m")
    if p == "column":
        d = math.hypot(col["position"][0] - key[0], col["position"][1] - key[1])
        ok = d <= _tol(ts).length + EPS
        return Check(p, sk, k, list(key), col["position"], d * 1000.0, "mm", ok,
                     "" if ok else f"position off by {d * 1000:.2f} mm")
    if p in ("column.inclined.bottom", "column.inclined.top"):
        pt = col.get("bottom_point" if p.endswith("bottom") else "top_point")
        tx, ty = _f(r["x2"]), _f(r["y2"])
        if pt is None:
            return Check(p, sk, k, [tx, ty], None, None, "", False, "the column is not reported as inclined")
        d = math.hypot(pt[0] - tx, pt[1] - ty)
        ok = d <= _tol(ts).length + EPS
        return Check(p, sk, k, [tx, ty], pt[:2], d * 1000.0, "mm", ok, "" if ok else f"off by {d * 1000:.2f} mm")
    act = {"column.base_z": col.get("base_z"), "column.top_z": col.get("top_z"),
           "column.section.0": col["section"][0] if col.get("section") else None,
           "column.section.1": col["section"][1] if col.get("section") else None,
           "column.shape": col.get("shape"),
           "column.spans_storeys": len(col["spans_storeys"]) if "spans_storeys" in col else 1}[p]
    return _judge(p, sk, k, KIND[p], exp, act, ts)


# ------------------------------------------------------------------------------------------
# KPIs
# ------------------------------------------------------------------------------------------
@dataclass
class ModelEval:
    id: str
    cls: str
    has_ground_truth: bool
    checks: list = field(default_factory=list)
    unmatched: dict = field(default_factory=dict)
    completeness: float | None = None
    completeness_kind: str = ""
    traceability: float | None = None
    deviations_mm: list = field(default_factory=list)
    deviations_deg: list = field(default_factory=list)
    note: str = ""
    scope: object = None
    second: object = None  # HumanComparison with <ID>.second.csv (addendum 2, B5 Should)


def non_null_values(doc: dict):
    """Yield (path, evidence list) for every non-null value in a result (for traceability)."""
    def walk(node, path):
        if isinstance(node, dict):
            if "value" in node and "evidence" in node:
                if node["value"] is not None:
                    yield path, node["evidence"]
                return
            if "evidence" in node and ("start" in node or "position" in node):
                yield path, node["evidence"]
                return
            for k, v in node.items():
                if k == "log":
                    continue
                yield from walk(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                yield from walk(v, f"{path}[{i}]")
    yield from walk(doc, "$")


def traceability(doc: dict, ifc_file) -> tuple[float | None, int, int]:
    total = ok = 0
    for _, ev in non_null_values(doc):
        total += 1
        good = False
        for g in ev or []:
            try:
                ifc_file.by_guid(g)
                good = True
                break
            except Exception:
                continue
        ok += good
    return (ok / total if total else None), ok, total


def self_declared_completeness(doc: dict) -> tuple[float, int, int]:
    req = got = 0
    for path in REQUIRED_SELF_DECLARED:
        req += 1
        got += _vo(_get(doc, *path)) is not None
    for st in doc.get("storeys", []):
        for path in REQUIRED_PER_STOREY:
            req += 1
            got += _vo(_get(st, *path)) is not None
    return got / req if req else 0.0, got, req


def ground_truth_completeness(checks: list[Check]) -> tuple[float | None, int, int]:
    rows = [c for c in checks if c.expected != "null" and not c.extra_result]
    if not rows:
        return None, 0, 0
    got = sum(1 for c in rows if c.actual is not None)
    return got / len(rows), got, len(rows)


def percentile(values, q):
    if not values:
        return None
    v = sorted(values)
    k = (len(v) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def evaluate_model(model_id: str, cls: str, doc: dict, rows: list[dict] | None, ifc_file=None,
                   scope: Scope | None = None) -> ModelEval:
    me = ModelEval(model_id, cls, bool(rows))
    me.scope = scope
    if rows and scope is not None and not scope.fixed:
        me.has_ground_truth = False
        me.note = scope.problem
        rows = None
    if rows:
        me.checks, me.unmatched = compare(doc, rows, scope=scope, tolerance_scale=profile_for_class(cls))
        me.completeness, _, _ = ground_truth_completeness(me.checks)
        me.completeness_kind = "ground truth"
        for c in me.checks:
            if c.deviation is None:
                continue
            if c.dev_unit == "mm":
                me.deviations_mm.append(c.deviation)
            elif c.dev_unit == "deg" and KIND.get(c.parameter) != "latlon":
                me.deviations_deg.append(c.deviation)
    else:
        me.completeness, _, _ = self_declared_completeness(doc)
        me.completeness_kind = "self-declared"
    if ifc_file is not None:
        me.traceability, _, _ = traceability(doc, ifc_file)
    return me


@dataclass
class HumanComparison:
    """Two architects' measurements of one model compared row by row (addendum 2, B5 Should; Q77)."""
    checks: list
    only_first: int
    only_second: int
    measured_by: tuple = ("", "")

    def deviations(self, unit):
        return [c.deviation for c in self.checks if c.deviation is not None and c.dev_unit == unit
                and KIND.get(c.parameter) != "latlon"]


def _row_xy(r):
    x1, y1, x2, y2 = (_f(r.get(k)) for k in ("x1", "y1", "x2", "y2"))
    if x1 is None or y1 is None:
        return None
    if x2 is not None and y2 is not None:
        return (x1 + x2) / 2.0, (y1 + y2) / 2.0
    return x1, y1


HUMAN_KIND = {"segment": "length", "plane": "length"}  # their value is a length; position decides the match


def compare_humans(first: list[dict], second: list[dict], tolerance_scale=SYNTH_TOL) -> HumanComparison:
    """Compare the rows of two measurers. Rows match on parameter and storey; rows with coordinates also on position
    (midpoint, or point), nearest first within MATCH_DIST. Values are compared with the same kinds and tolerances as
    extractor against human; positions of columns and inclined-column points by the distance between them, in mm.
    The first measurer's value is `expected`, the second's `actual`."""
    def groups(rows):
        out = {}
        for r in rows:
            out.setdefault((r["parameter"], (r.get("storey") or "").strip()), []).append(r)
        return out
    ga, gb = groups(first), groups(second)
    checks, only_a, only_b = [], 0, 0
    for key in sorted(set(ga) | set(gb)):
        a, b = ga.get(key, []), gb.get(key, [])
        par, storey = key
        if a and _row_xy(a[0]) is not None:
            a_xy = [r for r in a if _row_xy(r) is not None]
            b_xy = [r for r in b if _row_xy(r) is not None]
            pairs = _match(a_xy, b_xy, _row_xy, _row_xy)
            matched = [(a_xy[i], b_xy[j]) for i, j in sorted(pairs.items())]
            only_a += len(a) - len(matched)
            only_b += len(b) - len(matched)
        else:
            n = min(len(a), len(b))
            matched = list(zip(a[:n], b[:n]))
            only_a += len(a) - n
            only_b += len(b) - n
        kind = HUMAN_KIND.get(KIND.get(par, "length"), KIND.get(par, "length"))
        for ra, rb in matched:
            where = ", ".join(ra.get(k) for k in ("x1", "y1", "x2", "y2") if (ra.get(k) or "").strip())
            if kind in ("position", "point"):
                pa, pb = _row_xy(ra), _row_xy(rb)
                d = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
                checks.append(Check(par, storey, where, pa, pb, d * 1000.0, "mm", d <= _tol(tolerance_scale).length + EPS))
                continue
            if kind == "text":
                va, vb = (ra.get("value") or "").strip(), (rb.get("value") or "").strip()
                checks.append(Check(par, storey, where, va, vb, None, "", va == vb,
                                    "" if va == vb else "the two measurers disagree"))
                continue
            na, nb = ((r.get("value") or "").strip().lower() == "null" for r in (ra, rb))
            if na or nb:  # a value the measurer says does not exist
                checks.append(Check(par, storey, where, ra.get("value"), rb.get("value"), None, "", na and nb,
                                    "" if na and nb else "one measurer gives a value, the other null"))
                continue
            va, vb = _f(ra.get("value")), _f(rb.get("value"))
            if va is None or vb is None:
                checks.append(Check(par, storey, where, ra.get("value"), rb.get("value"), None, "", False,
                                    "a value is missing or not a number"))
                continue
            dev, unit, ok = _compare_number(kind, va, vb, tolerance_scale=tolerance_scale)
            checks.append(Check(par, storey, where, va, vb, dev, unit, ok))
    return HumanComparison(checks, only_a, only_b)


def load_result(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def summary_stats(values):
    if not values:
        return None, None, None
    return statistics.median(values), percentile(values, 0.95), max(values)


def evaluate(results: Path, ground_truth: Path, out: Path, timings: Path | None = None) -> dict:
    from .report_results import write_results
    return write_results(Path(results), Path(ground_truth), Path(out), timings)
