#!/usr/bin/env python3
"""Before-and-after table of the values a definition change moved (addendum 2, B9).

Usage:
    python tools/before_after.py OLD_DIR NEW_DIR --old-label "26 Nov 2026" --new-label "27 Nov 2026" [--out table.md]

OLD_DIR and NEW_DIR hold result JSON files with the same names, for example the committed results of
26 November (git show <commit>:results/public/<file>) and the current results/public/. Only values
that differ are listed. Storeys are matched by GlobalId.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _v(vo):
    return None if not isinstance(vo, dict) else vo.get("value")


def _fmt(x):
    if x is None:
        return "null"
    if isinstance(x, float):
        return f"{x:.3f}".rstrip("0").rstrip(".") if abs(x) < 1e6 else f"{x:.1f}"
    return str(x)


def building_values(d):
    b = d["building"]
    out = {
        "storey count": _v(b["storey_count"]),
        "footprint length (m)": _v(b["footprint"]["length"]),
        "footprint width (m)": _v(b["footprint"]["width"]),
        "footprint rotation (deg)": _v(b["footprint"]["rotation"]),
        "façade planes": len(b.get("facade_planes", [])),
        "open façade total length (m)": _v((b.get("open_facade") or {}).get("total_length")),
        "open façade total area (m²)": _v((b.get("open_facade") or {}).get("total_area")),
    }
    return out


def storey_values(st):
    sl = st["slab"]
    holes = _v(sl.get("holes")) or {}
    other = _v(sl.get("outlines_other")) or []
    segs = st.get("facade_segments", [])
    eo = (_v((st.get("facade") or {}).get("existing_openings")) or {})
    return {
        "slab area (m²)": _v(sl.get("area")),
        "slab gross area (m²)": _v(sl.get("gross_area")),
        "slab length (m)": _v(sl.get("length")),
        "slab width (m)": _v(sl.get("width")),
        "slab thickness (m)": _v(sl.get("thickness")),
        "holes": holes.get("count") if holes else None,
        "outline vertices": len(_v(sl.get("outline")) or []) or None,
        "other polygons": len(other),
        "roof slabs listed": len(st.get("roof_slabs", [])),
        "façade segments": len(segs),
        "null clear heights": sum(1 for s in segs if (s.get("opening") or {}).get("clear_height") is None),
        "total opening area (m²)": _v((st.get("facade") or {}).get("total_opening_area")),
        "windows and doors attached": sum(len(s.get("existing_openings", [])) for s in segs),
    }


def table(old_dir: Path, new_dir: Path, old_label: str, new_label: str) -> str:
    lines = [f"| Model | Where | Value | {old_label} | {new_label} |", "|---|---|---|---|---|"]
    for newp in sorted(new_dir.glob("*.json")):
        oldp = old_dir / newp.name
        if not oldp.exists():
            continue
        a, b = json.loads(oldp.read_text(encoding="utf-8")), json.loads(newp.read_text(encoding="utf-8"))
        mid = newp.stem.split("_")[0]
        va, vb = building_values(a), building_values(b)
        for k in va:
            if _fmt(va[k]) != _fmt(vb[k]):
                lines.append(f"| {mid} | building | {k} | {_fmt(va[k])} | {_fmt(vb[k])} |")
        old_st = {s["global_id"]: s for s in a["storeys"]}
        for s in b["storeys"]:
            o = old_st.get(s["global_id"])
            if o is None:
                continue
            sa, sb = storey_values(o), storey_values(s)
            where = f"storey {s.get('index')} {s.get('name') or ''}".strip()
            for k in sb:
                if _fmt(sa[k]) != _fmt(sb[k]):
                    lines.append(f"| {mid} | {where} | {k} | {_fmt(sa[k])} | {_fmt(sb[k])} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("old_dir", type=Path)
    ap.add_argument("new_dir", type=Path)
    ap.add_argument("--old-label", default="before")
    ap.add_argument("--new-label", default="after")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    md = table(a.old_dir, a.new_dir, a.old_label, a.new_label)
    if a.out:
        a.out.write_text(md, encoding="utf-8", newline="\n")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
