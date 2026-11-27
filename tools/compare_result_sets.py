#!/usr/bin/env python3
"""Compare result sets from several systems with `compare --tolerance` (addendum 2, B4).

Usage:
    python tools/compare_result_sets.py REFERENCE_DIR OTHER_DIR [OTHER_DIR ...] --out report.md

Each directory holds result JSON files with the same names (for example results/synthetic/ from
Windows, Ubuntu and macOS). Every file of each other set is compared with the same file of the
reference set. Exit code 0 when no difference is found, 4 otherwise. The report lists every
difference and every file present in one set only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from lynxtrace.tolerant import compare_tolerant


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("reference", type=Path)
    ap.add_argument("others", type=Path, nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    ref = {p.name: p for p in sorted(a.reference.rglob("*.json"))}
    lines = ["# Cross-platform comparison", "", f"Reference: `{a.reference}`. Tolerances: 1 mm, 0.01 degrees, "
             "0.01 m²; counts, labels and nulls exact; list order ignored.", ""]
    total = 0
    for other in a.others:
        got = {p.name: p for p in sorted(other.rglob("*.json"))}
        lines += [f"## `{other}`", "", "| File | Differences |", "|---|---|"]
        rows = []
        for name in sorted(set(ref) | set(got)):
            if name not in ref or name not in got:
                rows.append(f"| {name} | present only in {'the reference' if name in ref else other} |")
                total += 1
                continue
            items = compare_tolerant(json.loads(ref[name].read_text(encoding="utf-8")),
                                     json.loads(got[name].read_text(encoding="utf-8")))
            total += len(items)
            rows.append(f"| {name} | {len(items)} |")
            for it in items[:50]:
                rows.append(f"| &nbsp;&nbsp;{it['path']} | {it['a']} → {it['b']} ({it['kind']}) |")
        lines += rows + [""]
    lines.insert(4, f"**{total} difference(s) in total.**\n")
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {a.out}: {total} difference(s)")
    return 0 if total == 0 else 4


if __name__ == "__main__":
    sys.exit(main())
