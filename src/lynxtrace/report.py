"""Static HTML plan report: one file, inline SVG, no server, no external resources (spec section 2, Should)."""
from __future__ import annotations

import html
import math
from pathlib import Path

CONF_COLOUR = {"high": "#1f7a3a", "medium": "#b7791f", "low": "#c0392b"}
CSS = """
:root{--bg:#ffffff;--fg:#1d2330;--muted:#5b6475;--line:#d9dde5;--panel:#f5f7fa;--slab:#e8eef7;--slabline:#334155}
@media (prefers-color-scheme: dark){:root{--bg:#14171d;--fg:#e6e9ef;--muted:#a3abb9;--line:#323845;--panel:#1c2028;
--slab:#202a3a;--slabline:#cbd5e1}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,-apple-system,
"Segoe UI",Roboto,sans-serif}main{max-width:1100px;margin:0 auto;padding:24px 16px 48px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}
h3{font-size:15px;margin:20px 0 6px}.muted{color:var(--muted)}table{border-collapse:collapse;width:100%;margin:6px 0 12px;
font-variant-numeric:tabular-nums}th,td{text-align:left;padding:4px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-weight:600;background:var(--panel)}td.num{text-align:right}.conf{display:inline-block;padding:0 6px;border-radius:8px;
color:#fff;font-size:12px}.wrap{overflow-x:auto}svg{width:100%;max-width:640px;display:block;height:auto;background:var(--panel);border-radius:6px}
details{margin:4px 0}code{font-size:12px;word-break:break-all}.note{background:var(--panel);padding:8px 12px;border-radius:6px}
"""


def _e(x) -> str:
    return html.escape("" if x is None else str(x))


def _conf(c) -> str:
    if not c:
        return ""
    return f'<span class="conf" style="background:{CONF_COLOUR.get(c, "#666")}">{_e(c)}</span>'


def _num(v, nd=3):
    if v is None:
        return "null"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return f"{v:.{nd}f}"
    return _e(v)


def _vo_row(label, vo, nd=3):
    if vo is None:
        return ""
    if vo.get("value") is None:
        return (f"<tr><th>{_e(label)}</th><td>null</td><td></td><td colspan=2 class=muted>{_e(vo.get('reason'))}</td>"
                "</tr>")
    v = vo["value"]
    if isinstance(v, dict) and set(v) == {"count", "area"}:
        shown = f"{v['count']} hole(s), {v['area']:.2f}"
    elif isinstance(v, dict) and "windows_in_band" in v:
        shown = (f"windows: {v['windows_attached']} of {v['windows_in_band']} attached; "
                 f"doors: {v['doors_attached']} of {v['doors_in_band']} attached")
    elif isinstance(v, list) and v and isinstance(v[0], dict) and "relation" in v[0]:
        shown = _e("; ".join(f"{o['area']:.2f} m², {o['relation']}" for o in v))
    elif isinstance(v, dict) and "joints" in v:
        shown = _e(f"{v['joints']} joint(s), {v['wall_gaps']} wall gap(s), largest "
                   + (f"{v['largest_gap']:.3f} m" if v.get("largest_gap") is not None else "none"))
    elif isinstance(v, dict):
        shown = _e(", ".join(f"{k}: {x}" for k, x in v.items()))
    else:
        shown = _num(v, nd) if not isinstance(v, list) else _e(v)
    ev = vo.get("evidence", [])
    evs = f"<details><summary>{len(ev)} GlobalId(s)</summary><code>{_e(', '.join(ev))}</code></details>"
    unit = vo.get("unit", "")
    unit = "" if unit == "1" else unit  # no unit after dimensionless values (addendum 2, B8)
    return (f"<tr><th>{_e(label)}</th><td class=num>{shown} {_e(unit)}</td><td>{_conf(vo.get('confidence'))}"
            f"</td><td>{_e(vo.get('method'))}</td><td>{evs}</td></tr>")


class _Frame:
    def __init__(self, pts, width=900, pad=40):
        xs = [p[0] for p in pts] or [0, 1]
        ys = [p[1] for p in pts] or [0, 1]
        self.x0, self.y0 = min(xs), min(ys)
        w, h = max(max(xs) - self.x0, 1e-6), max(max(ys) - self.y0, 1e-6)
        self.s = (width - 2 * pad) / max(w, h)
        self.pad = pad
        self.w = width
        self.h = int(h * self.s + 2 * pad)
        self.hh = h

    def p(self, x, y):
        return self.pad + (x - self.x0) * self.s, self.pad + (self.hh - (y - self.y0)) * self.s


def _plan_svg(doc, st, frame: _Frame) -> str:
    out = [f'<svg viewBox="0 0 {frame.w} {frame.h}" role="img" aria-label="plan of {_e(st.get("name"))}">']
    for o in (st["slab"].get("outlines_other") or {}).get("value") or []:  # left out, with the reason
        pts = " ".join(f"{frame.p(x, y)[0]:.1f},{frame.p(x, y)[1]:.1f}" for x, y in o["ring"])
        out.append(f'<polygon points="{pts}" fill="#9aa3b2" fill-opacity="0.35" stroke="#7b8494" stroke-width="1">'
                   f'<title>not joined: {_e(o["relation"])}, {o["area"]:.2f} m²</title></polygon>')
        cx, cy = frame.p(sum(p[0] for p in o["ring"]) / len(o["ring"]), sum(p[1] for p in o["ring"]) / len(o["ring"]))
        out.append(f'<text x="{cx:.1f}" y="{cy:.1f}" font-size="10" text-anchor="middle" fill="var(--muted)">'
                   f'{_e(o["relation"])}</text>')
    for rs in st.get("roof_slabs") or []:  # roof slabs: dashed, left out of the floor plate
        if not rs.get("outline"):
            continue
        pts = " ".join(f"{frame.p(x, y)[0]:.1f},{frame.p(x, y)[1]:.1f}" for x, y in rs["outline"])
        out.append(f'<polygon points="{pts}" fill="none" stroke="var(--muted)" stroke-width="1.2" stroke-dasharray="6 4">'
                   f'<title>roof slab {_e(rs["global_id"])}{" (no type: inferred from its inclined top surface)" if rs.get("inferred") else ""} (not part of the floor plate)</title></polygon>')
    ring = (st["slab"].get("outline") or {}).get("value")
    if ring:
        pts = " ".join(f"{frame.p(x, y)[0]:.1f},{frame.p(x, y)[1]:.1f}" for x, y in ring)
        out.append(f'<polygon points="{pts}" fill="var(--slab)" stroke="var(--slabline)" stroke-width="1"/>')
    for i, s in enumerate(st.get("facade_segments", []), start=1):
        (ax, ay), (bx, by) = frame.p(*s["start"]), frame.p(*s["end"])
        col = CONF_COLOUR.get(s.get("confidence"), "#666")
        out.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{col}" stroke-width="4" '
                   f'stroke-linecap="round"><title>segment {i}: {s["length"]:.3f} m, azimuth {s["azimuth"]:.2f} deg'
                   f'</title></line>')
        mx, my = (s["start"][0] + s["end"][0]) / 2, (s["start"][1] + s["end"][1]) / 2
        n = s["plane"]["normal"]
        lx, ly = frame.p(mx + n[0] * 14 / frame.s, my + n[1] * 14 / frame.s)
        out.append(f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="12" text-anchor="middle" dominant-baseline="middle" '
                   f'fill="var(--fg)">{i}</text>')
    for c in st.get("columns", []):
        x, y = frame.p(*c["position"])
        a = max(c["section"][0] * frame.s, 3)
        col = CONF_COLOUR.get(c.get("confidence"), "#666")
        title = f"column {c['section'][0]:.3f} x {c['section'][1]:.3f} m, {c['base_z']:.3f} to {c['top_z']:.3f}"
        if c.get("shape") == "circular":
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{a / 2:.1f}" fill="{col}"><title>{title}</title></circle>')
        else:
            out.append(f'<rect x="{x - a / 2:.1f}" y="{y - a / 2:.1f}" width="{a:.1f}" height="{a:.1f}" fill="{col}">'
                       f'<title>{title}</title></rect>')
    tn = doc["project"]["true_north"].get("value") or [0, 1]
    cx, cy, r = frame.w - 30, 30, 18
    out.append(f'<g aria-label="north arrow"><circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="var(--muted)"/>'
               f'<line x1="{cx}" y1="{cy}" x2="{cx + tn[0] * r:.1f}" y2="{cy - tn[1] * r:.1f}" stroke="var(--fg)" '
               f'stroke-width="2"/><text x="{cx + tn[0] * (r + 9):.1f}" y="{cy - tn[1] * (r + 9):.1f}" font-size="11" '
               f'text-anchor="middle" dominant-baseline="middle" fill="var(--fg)">N</text></g>')
    out.append("</svg>")
    return "".join(out)


def _openings_text(items) -> str:
    return "; ".join(f"{o['ifc_class'][3:]} {o['width']:.2f} x {o['height']:.2f} at {o['position']:.2f}"
                     + (f", sill {o['sill_height']:.2f}" if o.get("sill_height") is not None else "") for o in items)


def render(doc: dict) -> str:
    src, b, site = doc["source"], doc["building"], doc["site"]
    all_pts = []
    for st in doc["storeys"]:
        ring = (st["slab"].get("outline") or {}).get("value") or []
        all_pts += [tuple(p) for p in ring]
        all_pts += [tuple(c["position"]) for c in st.get("columns", [])]
        all_pts += [tuple(q) for o in (st["slab"].get("outlines_other") or {}).get("value") or [] for q in o["ring"]]
        all_pts += [tuple(q) for rs in st.get("roof_slabs") or [] for q in rs.get("outline") or []]
    frame = _Frame(all_pts)
    tn = doc["project"]["true_north"]
    h = [f"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,"
         f"initial-scale=1'><title>LYNX TRACE {_e(src['file'])}</title><style>{CSS}</style></head><body><main>",
         f"<h1>LYNX TRACE plan report: {_e(src['file'])}</h1>",
         f"<p class=muted>{_e(src['ifc_schema'])} · {_e(src['application'])} · SHA-256 <code>{_e(src['sha256'])}</code>"
         f" · lynxtrace {_e(doc['log'].get('lynxtrace_version'))}</p>",
         "<p class=note>Values are computed from the model's geometry. Colours show confidence (green high, amber "
         "medium, red low). Hover a line or column for its numbers. Coordinates are the IFC project coordinates in "
         "metres. In the plans, grey areas are slabs that were not joined to the floor plate (with the reason) and "
         "dashed outlines are roof slabs.</p>",
         "<h2>Building</h2><div class=wrap><table><tr><th>Value</th><th>Result</th><th>Confidence</th><th>Method</th>"
         "<th>Evidence</th></tr>",
         _vo_row("height", b["height"]), _vo_row("storey count", b["storey_count"], 0),
         _vo_row("footprint length", b["footprint"]["length"]), _vo_row("footprint width", b["footprint"]["width"]),
         _vo_row("footprint rotation (deg)", b["footprint"]["rotation"], 2),
         _vo_row("true north" + (" (assumed)" if tn.get("assumed") else ""), tn),
         _vo_row("latitude", site["latitude"], 7), _vo_row("longitude", site["longitude"], 7),
         _vo_row("site elevation", site["elevation"]), _vo_row("map conversion (grid north)", site["map_conversion"]),
         _vo_row("open façade: total length", b["open_facade"]["total_length"]),
         _vo_row("open façade: total area", b["open_facade"]["total_area"], 2),
         "</table></div>"]
    pls = b.get("facade_planes", [])
    if pls:
        h.append(f"<h2>Façade planes ({len(pls)})</h2><p class=muted>Segments of all storeys on one vertical plane. "
                 "Length counts only where segments exist; area is the sum of segment length times floor height."
                 "</p><div class=wrap><table><tr><th>#</th><th>From</th><th>To</th><th>Length m</th><th>Height m</th>"
                 "<th>Area m²</th><th>Azimuth deg</th><th>Storey levels m</th><th>Columns along</th><th>Bays m</th>"
                 "<th>Confidence</th></tr>")
        for i, pl in enumerate(pls, start=1):
            e = pl["extent"]
            ncols = len(pl["columns_along"])
            h.append(f"<tr><td>{i}</td><td>{_num(e['start'][0])}, {_num(e['start'][1])}</td><td>{_num(e['end'][0])}, "
                     f"{_num(e['end'][1])}</td><td class=num>{_num(pl['length'])}</td><td class=num>"
                     f"{_num(pl['height'])}</td><td class=num>{_num(pl['area'], 2)}</td><td class=num>"
                     f"{_num(pl['azimuth'], 2)}</td><td>{_e(', '.join(f'{z:.3f}' for z in pl['storey_levels']))}</td>"
                     f"<td class=num>{ncols}</td><td>{_e(', '.join(f'{x:.3f}' for x in pl.get('bays', [])))}</td>"
                     f"<td>{_conf(pl['confidence'])}</td></tr>")
        h.append("</table></div>")
    for st in doc["storeys"]:
        sl = st["slab"]
        h.append(f"<h2>Storey {st.get('index', '')}: {_e(st.get('name'))}</h2>")
        h.append("<div class=wrap><table><tr><th>Value</th><th>Result</th><th>Confidence</th><th>Method</th>"
                 "<th>Evidence</th></tr>")
        h += [_vo_row("elevation", st["elevation"]), _vo_row("floor to floor", st["floor_to_floor"]),
              _vo_row("slab area", sl["area"], 2), _vo_row("slab gross area", sl["gross_area"], 2),
              _vo_row("slab length", sl["length"]), _vo_row("slab width", sl["width"]),
              _vo_row("slab thickness", sl["thickness"]), _vo_row("holes", sl["holes"]),
              _vo_row("joined slabs", sl.get("joined")), _vo_row("slabs not joined", sl.get("outlines_other")),
              _vo_row("façade total length", st["facade"]["total_length"]),
              _vo_row("façade total opening area", st["facade"]["total_opening_area"], 2),
              _vo_row("windows and doors in this storey's band", st["facade"].get("existing_openings"))]
        if st.get("roof_slabs"):
            h.append(f"<tr><th>roof slabs</th><td colspan=4>{len(st['roof_slabs'])} roof slab(s), left out of the floor "
                     "plate; dashed in the plan</td></tr>")
        h.append("</table></div>")
        if (sl.get("outline") or {}).get("value"):
            h.append(_plan_svg(doc, st, frame))
        segs = st.get("facade_segments", [])
        if segs:
            h.append("<h3>Façade segments</h3><div class=wrap><table><tr><th>#</th><th>Start</th><th>End</th>"
                     "<th>Length m</th><th>Floor height m</th><th>Clear height m</th><th>Opening area m²</th>"
                     "<th>Azimuth deg</th><th>Wall coverage</th><th>Offset m</th><th>Windows and doors</th>"
                     "<th>Confidence</th></tr>")
            for i, s in enumerate(segs, start=1):
                off = _num(s["offset_slab_to_wall"]) if s["offset_slab_to_wall"] is not None else \
                    f"null <span class=muted>({_e((s.get('reasons') or {}).get('offset_slab_to_wall'))})</span>"
                h.append(f"<tr><td>{i}</td><td>{_num(s['start'][0])}, {_num(s['start'][1])}</td><td>{_num(s['end'][0])}, "
                         f"{_num(s['end'][1])}</td><td class=num>{_num(s['length'])}</td><td class=num>"
                         f"{_num(s['height'])}</td><td class=num>{_num(s['opening']['clear_height'])}</td><td class=num>"
                         f"{_num(s['opening']['area'], 2)}</td><td class=num>{_num(s['azimuth'], 2)}</td><td class=num>"
                         f"{s['wall_coverage']:.3f}</td><td class=num>{off}</td><td>"
                         f"{_e(_openings_text(s.get('existing_openings', [])))}</td><td>{_conf(s['confidence'])}</td></tr>")
            h.append("</table></div>")
        cols = st.get("columns", [])
        if cols:
            h.append(f"<h3>Columns ({len(cols)})</h3><div class=wrap><table><tr><th>Position</th><th>Base z</th>"
                     "<th>Top z</th><th>Section m</th><th>Shape</th><th>Class</th><th>Notes</th><th>Confidence</th></tr>")
            for c in cols:
                notes = []
                if c.get("inclined"):
                    notes.append(f"inclined {c.get('lean', 0):.2f} deg")
                if c.get("spans_storeys"):
                    notes.append(f"spans {len(c['spans_storeys'])} storeys")
                h.append(f"<tr><td>{_num(c['position'][0])}, {_num(c['position'][1])}</td><td class=num>"
                         f"{_num(c['base_z'])}</td><td class=num>{_num(c['top_z'])}</td><td>{_num(c['section'][0])} x "
                         f"{_num(c['section'][1])}</td><td>{_e(c['shape'])}</td><td>{_e(c.get('ifc_class'))}</td>"
                         f"<td>{_e(', '.join(notes))}</td><td>{_conf(c['confidence'])}</td></tr>")
            h.append("</table></div>")
    warns = doc["log"].get("warnings", [])
    h.append(f"<h2>Warnings ({len(warns)})</h2>")
    if warns:
        h.append("<div class=wrap><table><tr><th>Code</th><th>Message</th><th>GlobalIds</th></tr>")
        for w in warns:
            h.append(f"<tr><td><code>{_e(w['code'])}</code></td><td>{_e(w['message'])}</td><td><code>"
                     f"{_e(', '.join(w['global_ids'][:5]))}{' …' if len(w['global_ids']) > 5 else ''}</code></td></tr>")
        h.append("</table></div>")
    else:
        h.append("<p>None.</p>")
    h.append("</main></body></html>\n")
    return "".join(h)


def write_report(doc: dict, path) -> None:
    Path(path).write_text(render(doc), encoding="utf-8", newline="\n")
