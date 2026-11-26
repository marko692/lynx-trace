#!/usr/bin/env python3
"""Write a LYNX TRACE result to a Rhino .3dm file (spec section 11).

Usage:
    python tools/export_3dm.py results/synthetic/S2.json S2.3dm [--module 1.5]

Layers: Outlines, Facades, Panels <module> m, Columns, North, Info. Units: metres.
The same export is available as `lynxtrace extract MODEL.ifc --out r.json --3dm out.3dm`.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from lynxtrace.export3dm import write_3dm


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("result", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--module", type=float, default=1.5, help="panel width in metres (default 1.5)")
    a = ap.parse_args(argv)
    try:
        doc = json.loads(a.result.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"export_3dm: cannot read {a.result}: {exc}", file=sys.stderr)
        return 2
    if a.module <= 0:
        print("export_3dm: --module must be greater than 0", file=sys.stderr)
        return 1
    counts = write_3dm(doc, a.out, a.module)
    print(f"wrote {a.out}: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
