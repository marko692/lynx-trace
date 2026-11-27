"""Output document: rounding on output only, schema validation, writing (spec section 6)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import jsonschema

from . import tolerances as T

SCHEMA_ID = "lynxtrace/0.2"
_SCHEMA_DIR = Path(__file__).resolve().parents[2] / "schema"
KNOWN_SCHEMAS = ("lynxtrace/0.1", "lynxtrace/0.2")

ROUND_RATIO = 6


def schema(version: str = SCHEMA_ID) -> dict:
    name = version.split("/")[-1]
    return json.loads((_SCHEMA_DIR / f"lynxtrace-{name}.schema.json").read_text(encoding="utf-8"))


def validate(doc: dict) -> list[str]:
    """Return a list of schema violations against the version the document declares (empty when valid)."""
    declared = doc.get("schema") if isinstance(doc, dict) else None
    if declared not in KNOWN_SCHEMAS:
        return [f"(root): unknown schema {declared!r}; known: {', '.join(KNOWN_SCHEMAS)}"]
    v = jsonschema.Draft202012Validator(schema(declared))
    errs = sorted(v.iter_errors(doc), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '(root)'}: {e.message}" for e in errs]


# ------------------------------------------------------------------------------------------
# Rounding
# ------------------------------------------------------------------------------------------
def r(x, nd):
    if x is None:
        return None
    if isinstance(x, bool):
        return x
    if isinstance(x, int):
        return x
    y = round(float(x), nd)
    if y == 0:
        y = 0.0
    if math.isnan(y) or math.isinf(y):
        raise ValueError("non-finite number in output")
    return y


def rp(p, nd=T.ROUND_LENGTH):
    return [r(c, nd) for c in p]


_UNIT_ND = {"m": T.ROUND_LENGTH, "m2": T.ROUND_AREA, "deg": T.ROUND_ANGLE, "1": T.ROUND_UNITLESS, "": None}


def round_value(vo: dict, nd: int | None = None) -> dict:
    if vo is None or vo.get("value") is None:
        return vo
    v = vo["value"]
    nd = _UNIT_ND.get(vo.get("unit"), None) if nd is None else nd
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        vo["value"] = r(v, nd) if nd is not None else v
    elif isinstance(v, list):
        if v and isinstance(v[0], (list, tuple)):
            vo["value"] = [rp(p, nd if nd is not None else T.ROUND_LENGTH) for p in v]
        else:
            vo["value"] = [r(c, nd if nd is not None else T.ROUND_UNITLESS) for c in v]
    return vo


def round_document(doc: dict) -> dict:
    p = doc["project"]
    round_value(p["true_north"], T.ROUND_UNITLESS)
    s = doc["site"]
    round_value(s["latitude"], T.ROUND_LATLON)
    round_value(s["longitude"], T.ROUND_LATLON)
    round_value(s["elevation"])
    mc = s["map_conversion"]
    if mc.get("value") is not None:
        v = mc["value"]
        for k in ("eastings", "northings", "orthogonal_height"):
            v[k] = r(v.get(k), T.ROUND_LENGTH)
        v["rotation"] = r(v.get("rotation"), T.ROUND_ANGLE)
        v["scale"] = r(v.get("scale"), T.ROUND_UNITLESS)
    b = doc["building"]
    for k in ("height", "storey_count"):
        round_value(b[k])
    for k in ("length", "width", "rotation"):
        round_value(b["footprint"][k])
    for k in ("total_length", "total_area"):
        round_value(b["open_facade"][k])
    for pl in b["facade_planes"]:
        pl["origin"] = rp(pl["origin"])
        pl["direction"] = rp(pl["direction"], T.ROUND_UNITLESS)
        pl["normal"] = rp(pl["normal"], T.ROUND_UNITLESS)
        pl["azimuth"] = r(pl["azimuth"], T.ROUND_ANGLE) % 360.0
        pl["extent"] = {k: rp(v) for k, v in pl["extent"].items()}
        pl["length"], pl["height"] = r(pl["length"], T.ROUND_LENGTH), r(pl["height"], T.ROUND_LENGTH)
        pl["area"] = r(pl["area"], T.ROUND_AREA)
        pl["storey_levels"] = [r(z, T.ROUND_LENGTH) for z in pl["storey_levels"]]
        for c in pl["columns_along"]:
            c["distance"], c["offset"] = r(c["distance"], T.ROUND_LENGTH), r(c["offset"], T.ROUND_LENGTH)
        pl["bays"] = [r(x, T.ROUND_LENGTH) for x in pl["bays"]]
    for st in doc["storeys"]:
        for rs in st.get("roof_slabs", []):
            if rs["outline"] is not None:
                rs["outline"] = [rp(q) for q in rs["outline"]]
        round_value(st["elevation"])
        round_value(st["floor_to_floor"])
        sl = st["slab"]
        for k in ("area", "gross_area", "length", "width", "thickness"):
            round_value(sl[k])
        round_value(sl["outline"], T.ROUND_LENGTH)
        if "outlines_other" in sl and sl["outlines_other"].get("value") is not None:
            for item in sl["outlines_other"]["value"]:
                item["ring"] = [rp(q) for q in item["ring"]]
                item["area"] = r(item["area"], T.ROUND_AREA)
        if "joined" in sl and sl["joined"].get("value") is not None:
            sl["joined"]["value"]["largest_gap"] = r(sl["joined"]["value"]["largest_gap"], T.ROUND_LENGTH)
        h = sl["holes"]
        if h.get("value") is not None:
            h["value"]["area"] = r(h["value"]["area"], T.ROUND_AREA)
        for k in ("total_length", "total_opening_area"):
            round_value(st["facade"][k])
        for seg in st["facade_segments"]:
            op = seg["opening"]
            for k in ("length", "clear_height", "floor_to_floor", "slab_top"):
                op[k] = r(op[k], T.ROUND_LENGTH)
            op["area"] = r(op["area"], T.ROUND_AREA)
            for eo in seg.get("existing_openings", []):
                eo["center"] = rp(eo["center"])
                for k in ("position", "start", "end", "width", "sill_height", "height"):
                    eo[k] = r(eo.get(k), T.ROUND_LENGTH)
            seg["start"], seg["end"] = rp(seg["start"]), rp(seg["end"])
            seg["length"] = r(seg["length"], T.ROUND_LENGTH)
            seg["height"] = r(seg["height"], T.ROUND_LENGTH)
            seg["azimuth"] = r(seg["azimuth"], T.ROUND_ANGLE) % 360.0
            seg["plane"]["origin"] = rp(seg["plane"]["origin"])
            seg["plane"]["normal"] = rp(seg["plane"]["normal"], T.ROUND_UNITLESS)
            seg["wall_coverage"] = r(seg["wall_coverage"], ROUND_RATIO)
            seg["offset_slab_to_wall"] = r(seg["offset_slab_to_wall"], T.ROUND_LENGTH)
        for c in st["columns"]:
            c["position"] = rp(c["position"])
            c["base_z"], c["top_z"] = r(c["base_z"], T.ROUND_LENGTH), r(c["top_z"], T.ROUND_LENGTH)
            c["section"] = rp(c["section"])
            if "fill_ratio" in c:
                c["fill_ratio"] = r(c["fill_ratio"], ROUND_RATIO)
            if "lean" in c:
                c["lean"] = r(c["lean"], T.ROUND_ANGLE)
            for k in ("bottom_point", "top_point"):
                if k in c:
                    c[k] = rp(c[k])
    return doc


def dumps(doc: dict) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def write(doc: dict, path: str | Path) -> None:
    Path(path).write_bytes(dumps(doc).encode("utf-8"))
