"""LYNX TRACE reader core: a result document to plain lists (spec section 11).

Pure Python, standard library only, no Rhino imports, so it can be unit-tested outside Rhino
and imported by the Grasshopper script component (lynxtrace_reader.py) and by
tools/export_3dm.py. All coordinates are metres in the IFC project coordinate system, Z up.

Every function takes the parsed result document (a dict) and returns lists of tuples:
points are (x, y, z); a closed polyline repeats its first point at the end.
"""
from __future__ import annotations

import json
import math

PANEL_MIN = 0.001  # a remainder panel narrower than 1 mm is dropped


def clean_path(raw_path: str | None) -> str:
    """Strip Panel whitespace/newlines and surrounding quotes (e.g. Windows 'Copy as path')."""
    if not raw_path:
        return ""
    text = str(raw_path).strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ('"', "'"):
        text = text[1:-1].strip()
    return text


def load(json_text: str | None = None, path: str | None = None) -> dict:
    """Parse a result document from text or from a file. Text wins when both are given."""
    text = json_text.strip() if isinstance(json_text, str) else ""
    cleaned = clean_path(path)
    if text:
        doc = json.loads(text)
    elif cleaned:
        with open(cleaned, encoding="utf-8") as fh:
            doc = json.load(fh)
    else:
        raise ValueError("give json_text or path")
    if not isinstance(doc, dict) or doc.get("schema") not in ("lynxtrace/0.1", "lynxtrace/0.2"):
        raise ValueError("not a lynxtrace/0.1 or 0.2 result document")
    return doc


def storey_list(doc: dict, storey: int = 0) -> list[dict]:
    """All storeys for storey = 0, otherwise storey number 1 to N, counted from the lowest.

    The numbering is the 1-based `index` of the result (Q46). None or a negative value also gives all storeys.
    """
    sts = doc.get("storeys", [])
    if storey is None or storey <= 0:
        return list(sts)
    if storey > len(sts):
        raise IndexError(f"storey {storey} out of range: the model has {len(sts)} storeys (1 to {len(sts)}; 0 shows all)")
    return [sts[storey - 1]]


def _elev(st: dict) -> float:
    v = (st.get("elevation") or {}).get("value")
    return float(v) if v is not None else 0.0


def outlines(doc: dict, storey: int = 0) -> list[list[tuple]]:
    """Closed slab outline per storey, at the storey elevation."""
    out = []
    for st in storey_list(doc, storey):
        ring = (st.get("slab", {}).get("outline") or {}).get("value")
        if not ring:
            continue
        z = _elev(st)
        pts = [(float(x), float(y), z) for x, y in ring]
        out.append(pts + [pts[0]])
    return out


def _rect(p, q, z0, z1) -> list[tuple]:
    a, b = (p[0], p[1], z0), (q[0], q[1], z0)
    return [a, b, (q[0], q[1], z1), (p[0], p[1], z1), a]


def facades(doc: dict, storey: int = 0) -> list[list[tuple]]:
    """One closed rectangle per façade segment: from the storey elevation up by the segment height."""
    out = []
    for st in storey_list(doc, storey):
        z = _elev(st)
        for s in st.get("facade_segments", []):
            if s.get("height") is None:
                continue
            out.append(_rect(s["start"], s["end"], z, z + float(s["height"])))
    return out


def panels(doc: dict, module: float, storey: int = 0) -> list[list[tuple]]:
    """Façade rectangles divided into panels of width `module` (metres), from each segment's start.
    The last panel of a segment takes the remainder; a remainder below 1 mm is dropped."""
    module = float(module)
    if not module > 0:
        raise ValueError("module (panel width) must be greater than 0")
    out = []
    for st in storey_list(doc, storey):
        z = _elev(st)
        for s in st.get("facade_segments", []):
            if s.get("height") is None:
                continue
            (x0, y0), (x1, y1) = s["start"], s["end"]
            length = math.hypot(x1 - x0, y1 - y0)
            if length <= 0:
                continue
            ux, uy = (x1 - x0) / length, (y1 - y0) / length
            n_full = int(math.floor(length / module + 1e-9))
            stations = [i * module for i in range(n_full + 1)]
            if length - stations[-1] >= PANEL_MIN:
                stations.append(length)
            for a, b in zip(stations[:-1], stations[1:]):
                p = (x0 + ux * a, y0 + uy * a)
                q = (x0 + ux * b, y0 + uy * b)
                out.append(_rect(p, q, z, z + float(s["height"])))
    return out


def columns(doc: dict, storey: int = 0) -> list[tuple]:
    """One (base point, top point) pair per column. An inclined column runs between its two
    reported end points; a vertical one stands on its plan position."""
    out = []
    for st in storey_list(doc, storey):
        for c in st.get("columns", []):
            if c.get("inclined") and c.get("bottom_point") and c.get("top_point"):
                out.append((tuple(c["bottom_point"]), tuple(c["top_point"])))
            else:
                x, y = c["position"]
                out.append(((x, y, float(c["base_z"])), (x, y, float(c["top_z"]))))
    return out


def north(doc: dict, length: float | None = None) -> tuple:
    """A line from the centre of the lowest outline pointing to true north.
    Returns (start, end, assumed): assumed is True when the file had no TrueNorth."""
    tn = doc.get("project", {}).get("true_north", {})
    v = tn.get("value") or [0.0, 1.0]
    rings = outlines(doc)
    if rings:
        pts = rings[0][:-1]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        cz = pts[0][2]
    else:
        cx = cy = cz = 0.0
    if length is None:
        fl = (doc.get("building", {}).get("footprint", {}).get("length") or {}).get("value")
        length = 0.25 * float(fl) if fl else 5.0
    return (cx, cy, cz), (cx + v[0] * length, cy + v[1] * length, cz), bool(tn.get("assumed"))


def info(doc: dict) -> list[str]:
    """Short text lines for a Grasshopper panel."""
    src = doc.get("source", {})
    b = doc.get("building", {})

    def val(vo, unit=""):
        if not vo:
            return "n/a"
        if vo.get("value") is None:
            return f"null ({vo.get('reason', 'no reason')})"
        return f"{vo['value']}{unit} [{vo.get('confidence', '')}]"

    lines = [
        f"file: {src.get('file')} ({src.get('ifc_schema')})",
        f"application: {src.get('application')}",
        f"height: {val(b.get('height'), ' m')}",
        f"storeys: {len(doc.get('storeys', []))}",
        f"footprint: {val((b.get('footprint') or {}).get('length'), ' m')} x "
        f"{val((b.get('footprint') or {}).get('width'), ' m')}",
        f"true north: {val(doc.get('project', {}).get('true_north'))}",
        f"warnings: {len(doc.get('log', {}).get('warnings', []))}",
    ]
    for i, st in enumerate(doc.get("storeys", []), start=1):
        lines.append(f"storey {i}: {st.get('name')} at {val(st.get('elevation'), ' m')}, "
                     f"{len(st.get('facade_segments', []))} facade segments, {len(st.get('columns', []))} columns")
    return lines


# ------------------------------------------------------------------------------------------
# Façade planes (addendum 1, A2)
# ------------------------------------------------------------------------------------------
def _planes(doc: dict) -> list[dict]:
    return [p for p in doc.get("building", {}).get("facade_planes", []) if p.get("height") is not None]


def _plane_point(pl: dict, t: float, z: float) -> tuple:
    (x0, y0), (dx, dy) = pl["extent"]["start"], pl["direction"]
    return (x0 + dx * t, y0 + dy * t, z)


def _plane_span(pl: dict) -> float:
    (x0, y0), (x1, y1) = pl["extent"]["start"], pl["extent"]["end"]
    return math.hypot(x1 - x0, y1 - y0)


def plane_surfaces(doc: dict) -> list[list[tuple]]:
    """One rectangle per façade plane: its plan extent, from the lowest slab top up by its height.
    Four corners: start-bottom, end-bottom, end-top, start-top."""
    out = []
    for pl in _planes(doc):
        z0 = pl["origin"][2]
        z1 = z0 + pl["height"]
        L = _plane_span(pl)
        out.append([_plane_point(pl, 0.0, z0), _plane_point(pl, L, z0), _plane_point(pl, L, z1),
                    _plane_point(pl, 0.0, z1)])
    return out


def plane_lines(doc: dict) -> list[tuple]:
    """Storey lines (one horizontal line per storey level, across the plane) and column axes
    (one vertical line per column position along the plane), as (start, end) pairs."""
    out = []
    for pl in _planes(doc):
        z0 = pl["origin"][2]
        z1 = z0 + pl["height"]
        L = _plane_span(pl)
        for z in pl.get("storey_levels", []):
            out.append((_plane_point(pl, 0.0, z), _plane_point(pl, L, z)))
        seen = []
        for c in pl.get("columns_along", []):
            t = c["distance"]
            if any(abs(t - s) <= 0.001 for s in seen):
                continue
            seen.append(t)
            out.append((_plane_point(pl, t, z0), _plane_point(pl, t, z1)))
    return out


def plane_panels(doc: dict, module: float) -> list[list[tuple]]:
    """Panels per façade plane on one grid: joints at multiples of `module` from the plane's start,
    so they line up across storeys. Each member segment gets the panels that fall on it, from its
    slab level up by its floor-to-floor height."""
    module = float(module)
    if not module > 0:
        raise ValueError("module (panel width) must be greater than 0")
    sts = {st.get("index"): st for st in doc.get("storeys", [])}
    out = []
    for pl in _planes(doc):
        (x0, y0), (dx, dy) = pl["extent"]["start"], pl["direction"]
        for ref in pl["segments"]:
            st = sts.get(ref["storey_index"])
            if st is None:
                continue
            seg = st["facade_segments"][ref["segment_position"]]
            if seg.get("height") is None:
                continue
            z = seg.get("opening", {}).get("slab_top")
            z = _elev(st) if z is None else float(z)
            ta = (seg["start"][0] - x0) * dx + (seg["start"][1] - y0) * dy
            tb = (seg["end"][0] - x0) * dx + (seg["end"][1] - y0) * dy
            a, b = min(ta, tb), max(ta, tb)
            cuts = [a] + [k * module for k in range(int(math.floor(a / module + 1e-9)) + 1,
                                                    int(math.ceil(b / module - 1e-9)))] + [b]
            for u, v in zip(cuts[:-1], cuts[1:]):
                if v - u < PANEL_MIN:
                    continue
                p, q = _plane_point(pl, u, 0.0), _plane_point(pl, v, 0.0)
                out.append(_rect(p[:2], q[:2], z, z + float(seg["height"])))
    return out
