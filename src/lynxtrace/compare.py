"""Differences between two results for the same building (spec section 5, `lynxtrace compare`).

Typical use: the same design exported from two authoring tools (authored model A02).
Storeys are matched by index (lowest first), façade segments by midpoint and columns by
position, nearest first within 0.5 m. Items without a partner are listed.
"""
from __future__ import annotations

import math

from .evaluate import MATCH_DIST, _match
from .orientation import north_angle


def _v(vo):
    return None if vo is None else vo.get("value")


def _row(rows, parameter, key, a, b, unit, kind="number"):
    diff = None
    note = ""
    if a is None and b is None:
        note = "null in both"
    elif a is None or b is None:
        note = "null in " + ("A" if a is None else "B")
    elif kind == "angle":
        diff = abs((b - a + 180.0) % 360.0 - 180.0)
    elif kind == "axis":
        diff = abs((b - a + 90.0) % 180.0 - 90.0)
    elif kind == "text":
        note = "same" if a == b else "different"
    else:
        diff = abs(b - a)
    rows.append({"parameter": parameter, "key": key, "a": a, "b": b, "diff": diff, "unit": unit, "note": note})


def compare_documents(a: dict, b: dict) -> list[dict]:
    rows: list[dict] = []
    ba, bb = a["building"], b["building"]
    _row(rows, "building.height", "", _v(ba["height"]), _v(bb["height"]), "m")
    _row(rows, "building.storey_count", "", _v(ba["storey_count"]), _v(bb["storey_count"]), "")
    for k in ("length", "width"):
        _row(rows, f"building.footprint.{k}", "", _v(ba["footprint"][k]), _v(bb["footprint"][k]), "m")
    _row(rows, "building.footprint.rotation", "", _v(ba["footprint"]["rotation"]), _v(bb["footprint"]["rotation"]),
         "deg", "axis")
    tna, tnb = _v(a["project"]["true_north"]), _v(b["project"]["true_north"])
    _row(rows, "project.true_north.angle", "", north_angle(tna) if tna else None, north_angle(tnb) if tnb else None,
         "deg", "angle")
    for k in ("latitude", "longitude"):
        _row(rows, f"site.{k}", "", _v(a["site"][k]), _v(b["site"][k]), "deg")
    _row(rows, "site.elevation", "", _v(a["site"]["elevation"]), _v(b["site"]["elevation"]), "m")
    for k in ("total_length", "total_area"):
        _row(rows, f"building.open_facade.{k}", "", _v(ba.get("open_facade", {}).get(k)),
             _v(bb.get("open_facade", {}).get(k)), "m2" if k == "total_area" else "m")
    pa, pb = ba.get("facade_planes", []), bb.get("facade_planes", [])
    pmid = lambda pl: ((pl["extent"]["start"][0] + pl["extent"]["end"][0]) / 2,
                       (pl["extent"]["start"][1] + pl["extent"]["end"][1]) / 2)
    m = _match(pa, pb, pmid, pmid)
    for ia, x in enumerate(pa):
        pk = f"plane at ({pmid(x)[0]:.2f}, {pmid(x)[1]:.2f})"
        if ia not in m:
            rows.append({"parameter": "facade.plane", "key": pk, "a": round(x["length"], 3), "b": None, "diff": None,
                         "unit": "m", "note": f"no plane in B within {MATCH_DIST} m"})
            continue
        y = pb[m[ia]]
        _row(rows, "facade.plane.length", pk, x["length"], y["length"], "m")
        _row(rows, "facade.plane.height", pk, x["height"], y["height"], "m")
        _row(rows, "facade.plane.azimuth", pk, x["azimuth"], y["azimuth"], "deg", "angle")
    for jb, y in enumerate(pb):
        if jb not in m.values():
            rows.append({"parameter": "facade.plane", "key": f"plane at ({pmid(y)[0]:.2f}, {pmid(y)[1]:.2f})",
                         "a": None, "b": round(y["length"], 3), "diff": None, "unit": "m",
                         "note": f"no plane in A within {MATCH_DIST} m"})

    sa, sb = a["storeys"], b["storeys"]
    if len(sa) != len(sb):
        rows.append({"parameter": "storeys", "key": "", "a": len(sa), "b": len(sb), "diff": abs(len(sa) - len(sb)),
                     "unit": "", "note": "different number of storeys; storeys are matched by index"})
    for i in range(max(len(sa), len(sb))):
        x = sa[i] if i < len(sa) else None
        y = sb[i] if i < len(sb) else None
        key = f"storey {i + 1}"
        if x is None or y is None:
            rows.append({"parameter": "storey", "key": key, "a": x and x["name"], "b": y and y["name"], "diff": None,
                         "unit": "", "note": "storey only in " + ("A" if y is None else "B")})
            continue
        _row(rows, "storey.elevation", key, _v(x["elevation"]), _v(y["elevation"]), "m")
        _row(rows, "storey.floor_to_floor", key, _v(x["floor_to_floor"]), _v(y["floor_to_floor"]), "m")
        for k in ("area", "gross_area", "length", "width", "thickness"):
            _row(rows, f"slab.{k}", key, _v(x["slab"][k]), _v(y["slab"][k]), "m2" if "area" in k else "m")
        for k in ("total_length", "total_opening_area"):
            _row(rows, f"facade.{k}", key, _v(x.get("facade", {}).get(k)), _v(y.get("facade", {}).get(k)),
                 "m2" if "area" in k else "m")
        segs_a, segs_b = x["facade_segments"], y["facade_segments"]
        mid = lambda s: ((s["start"][0] + s["end"][0]) / 2, (s["start"][1] + s["end"][1]) / 2)
        m = _match(segs_a, segs_b, mid, mid)
        for ia, sa_ in enumerate(segs_a):
            sk = f"{key} segment at ({mid(sa_)[0]:.2f}, {mid(sa_)[1]:.2f})"
            if ia not in m:
                rows.append({"parameter": "facade.segment", "key": sk, "a": round(sa_["length"], 3), "b": None,
                             "diff": None, "unit": "m", "note": f"no segment in B within {MATCH_DIST} m"})
                continue
            sb_ = segs_b[m[ia]]
            _row(rows, "facade.length", sk, sa_["length"], sb_["length"], "m")
            _row(rows, "facade.azimuth", sk, sa_["azimuth"], sb_["azimuth"], "deg", "angle")
            _row(rows, "facade.wall_coverage", sk, sa_["wall_coverage"], sb_["wall_coverage"], "")
            _row(rows, "facade.offset", sk, sa_["offset_slab_to_wall"], sb_["offset_slab_to_wall"], "m")
            _row(rows, "facade.opening_height", sk, (sa_.get("opening") or {}).get("clear_height"),
                 (sb_.get("opening") or {}).get("clear_height"), "m")
        for jb, sb_ in enumerate(segs_b):
            if jb not in m.values():
                rows.append({"parameter": "facade.segment", "key": f"{key} segment at ({mid(sb_)[0]:.2f}, "
                             f"{mid(sb_)[1]:.2f})", "a": None, "b": round(sb_["length"], 3), "diff": None,
                             "unit": "m", "note": f"no segment in A within {MATCH_DIST} m"})
        ca, cb = x["columns"], y["columns"]
        pos = lambda c: tuple(c["position"])
        m = _match(ca, cb, pos, pos)
        for ia, c in enumerate(ca):
            ck = f"{key} column at ({c['position'][0]:.2f}, {c['position'][1]:.2f})"
            if ia not in m:
                rows.append({"parameter": "column", "key": ck, "a": "present", "b": None, "diff": None, "unit": "",
                             "note": f"no column in B within {MATCH_DIST} m"})
                continue
            d = cb[m[ia]]
            rows.append({"parameter": "column.position", "key": ck, "a": c["position"], "b": d["position"],
                         "diff": math.dist(c["position"], d["position"]), "unit": "m", "note": ""})
            _row(rows, "column.base_z", ck, c["base_z"], d["base_z"], "m")
            _row(rows, "column.top_z", ck, c["top_z"], d["top_z"], "m")
            _row(rows, "column.section.0", ck, c["section"][0], d["section"][0], "m")
            _row(rows, "column.section.1", ck, c["section"][1], d["section"][1], "m")
        for jb, d in enumerate(cb):
            if jb not in m.values():
                rows.append({"parameter": "column", "key": f"{key} column at ({d['position'][0]:.2f}, "
                             f"{d['position'][1]:.2f})", "a": None, "b": "present", "diff": None, "unit": "",
                             "note": f"no column in A within {MATCH_DIST} m"})
    return rows


def _fmt(x):
    if x is None:
        return ""
    if isinstance(x, float):
        return f"{x:.3f}"
    if isinstance(x, list):
        return "(" + ", ".join(f"{v:.3f}" for v in x) + ")"
    return str(x)


def to_markdown(rows: list[dict], name_a: str, name_b: str) -> str:
    diffs = [r for r in rows if r["diff"] is not None]
    unmatched = [r for r in rows if r["note"].startswith(("no ", "storey only", "null in A", "null in B"))]
    by_unit = {}
    for r in diffs:
        by_unit.setdefault(r["unit"] or "-", []).append(r["diff"])
    lines = [f"# Comparison: A = `{name_a}`, B = `{name_b}`", "",
             f"{len(rows)} comparisons, {len(unmatched)} items present or non-null on one side only.", ""]
    if by_unit:
        lines += ["| Unit | Largest difference | Compared values |", "|---|---|---|"]
        for u, v in sorted(by_unit.items()):
            lines.append(f"| {u} | {max(v):.3f} | {len(v)} |")
        lines.append("")
    lines += ["| Parameter | Where | A | B | Difference | Unit | Note |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['parameter']} | {r['key']} | {_fmt(r['a'])} | {_fmt(r['b'])} | {_fmt(r['diff'])} | "
                     f"{r['unit']} | {r['note']} |")
    return "\n".join(lines) + "\n"
