#!/usr/bin/env python3
"""Table of the values that changed between versions (addendum 2, B9; addendum 3, C5).

Usage:
    python tools/before_after.py DIR1 DIR2 [DIR3 ...] --labels "v0.1" "v0.2" "v0.2.1" [--out table.md]

Each directory holds result JSON files with the same names, for example the results committed for one version
(git show <commit>:results/public/<file>) and the current results/public/. A value is listed when it differs
between any two of the versions. Storeys are matched by GlobalId; the models are those of the last directory.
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


def table(dirs: list[Path], labels: list[str]) -> str:
    lines = ["| Model | Where | Value | " + " | ".join(labels) + " |", "|---|---|---|" + "---|" * len(labels)]
    for lastp in sorted(dirs[-1].glob("*.json")):
        paths = [d / lastp.name for d in dirs]
        if not all(p.exists() for p in paths):
            continue
        docs = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
        mid = lastp.stem.split("_")[0]
        bvals = [building_values(d) for d in docs]
        for k in bvals[-1]:
            vals = [_fmt(b[k]) for b in bvals]
            if len(set(vals)) > 1:
                lines.append(f"| {mid} | building | {k} | " + " | ".join(vals) + " |")
        maps = [{s["global_id"]: s for s in d["storeys"]} for d in docs]
        for s in docs[-1]["storeys"]:
            sts = [m.get(s["global_id"]) for m in maps]
            if any(x is None for x in sts):
                continue
            svals = [storey_values(x) for x in sts]
            where = f"storey {s.get('index')} {s.get('name') or ''}".strip()
            for k in svals[-1]:
                vals = [_fmt(v[k]) for v in svals]
                if len(set(vals)) > 1:
                    lines.append(f"| {mid} | {where} | {k} | " + " | ".join(vals) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dirs", type=Path, nargs="+")
    ap.add_argument("--labels", nargs="+")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    labels = a.labels or [d.name for d in a.dirs]
    if len(labels) != len(a.dirs) or len(a.dirs) < 2:
        ap.error("give two or more directories and one label per directory")
    md = table(a.dirs, labels)
    if a.out:
        a.out.write_text(md, encoding="utf-8", newline="\n")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
