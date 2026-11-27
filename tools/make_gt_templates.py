#!/usr/bin/env python3
"""Write empty ground-truth templates for the authored (A) and public (P) models (spec 9.2 to 9.4).

Rule R6: these templates stay empty until a human architect measures the values blind, following
docs/ground-truth-protocol.md. This script never fills in a value and never reads extractor output.
It rewrites a template only while its metadata file names nobody in `measured_by`, so measured files are safe.
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from lynxtrace.scope import DEFAULT_PUBLIC, EVERYTHING

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["parameter", "storey", "x1", "y1", "x2", "y2", "value", "unit", "note"]
ROWS = [
    ("building.height", "", "m", "Z_top minus Z_base (definitions 7.2)"),
    ("building.storey_count", "", "1", "storeys that contain at least one slab other than a landing"),
    ("building.footprint.length", "", "m", "long side of the minimum rotated rectangle of all slab outlines"),
    ("building.footprint.width", "", "m", "short side of that rectangle"),
    ("building.footprint.rotation", "", "deg", "azimuth of the long side, clockwise from true north, 0 to 180"),
    ("project.true_north.angle", "", "deg", "angle from the project Y axis to true north, anticlockwise positive"),
    ("site.latitude", "", "deg", "decimal degrees; write null if the model has none"),
    ("site.longitude", "", "deg", "decimal degrees; write null if the model has none"),
    ("site.elevation", "", "m", "write null if the model has none"),
    ("storey.elevation", "1", "m", "one row per storey; storey 1 is the lowest"),
    ("storey.floor_to_floor", "1", "m", "one row per storey"),
    ("slab.area", "1", "m2", "one row per storey: area inside the outline minus holes"),
    ("slab.gross_area", "1", "m2", "area inside the outline"),
    ("slab.length", "1", "m", "long side of the minimum rotated rectangle of the outline"),
    ("slab.width", "1", "m", "short side of that rectangle"),
    ("slab.thickness", "1", "m", "most common slab thickness of the storey"),
    ("slab.holes.count", "1", "1", "number of holes in the outline"),
    ("slab.holes.area", "1", "m2", "total area of those holes"),
    ("facade.segment", "1", "m", "one row per facade segment: x1,y1 start and x2,y2 end in project coordinates; value = length"),
    ("facade.azimuth", "1", "deg", "same x1..y2 as the segment row; outward direction, clockwise from true north"),
    ("facade.height", "1", "m", "same x1..y2 as the segment row; the storey's floor-to-floor"),
    ("facade.opening_height", "1", "m", "same x1..y2 as the segment row; clear height from slab top to the underside above"),
    ("facade.plane", "", "m", "one row per facade plane: x1,y1 first and x2,y2 last point in plan; value = plane height"),
    ("facade.plane.length", "", "m", "same x1..y2 as the plane row: length covered by facade segments"),
    ("facade.existing_opening", "1", "m", "one row per window or door in an external wall: x1,y1 = centre in plan; value = width"),
    ("facade.existing_opening.sill", "1", "m", "same x1,y1: sill height above the storey's slab top"),
    ("facade.existing_opening.height", "1", "m", "same x1,y1: height of the window or door"),
    ("column", "1", "m", "one row per column: x1,y1 = centre of the column footprint; value empty"),
    ("column.base_z", "1", "m", "same x1,y1 as the column row"),
    ("column.top_z", "1", "m", "same x1,y1 as the column row"),
    ("column.section.0", "1", "m", "same x1,y1; the larger side of the column section"),
    ("column.section.1", "1", "m", "same x1,y1; the smaller side"),
]
MODELS = {
    "authored": {
        "A01": "single-storey rectangle", "A02": "multi-storey rectangle with a column grid, exported from two tools "
        "(one ground truth for both exports)", "A03": "L-shaped multi-storey", "A04": "multi-storey with non-orthogonal "
        "facade planes"},
    "public": {"P05": "KIT FZK-Haus", "P06": "KIT Institute Var 2", "P07": "Duplex Apartment (architecture)",
               "P08": "Schependomlaan design model"},
    "public_heldout": {"P09": "held-out model 1 (chosen by a human from benchmark/public_heldout/CANDIDATES.md)",
                       "P10": "held-out model 2 (chosen by a human from benchmark/public_heldout/CANDIDATES.md)"},
}


def main():
    for cls, models in MODELS.items():
        d = ROOT / "benchmark" / "ground_truth" / cls
        d.mkdir(parents=True, exist_ok=True)
        for mid, desc in models.items():
            csv_path, meta_path = d / f"{mid}.csv", d / f"{mid}.meta.json"
            measured = meta_path.exists() and json.loads(meta_path.read_text(encoding="utf-8")).get("measured_by")
            if not measured:
                buf = io.StringIO()
                w = csv.writer(buf, lineterminator="\n")
                w.writerow(FIELDS)
                for p, st, unit, note in ROWS:
                    w.writerow([p, st, "", "", "", "", "", unit, f"TEMPLATE: {note}"])
                csv_path.write_text(buf.getvalue(), encoding="utf-8", newline="\n")
            if not measured:
                meta = {"id": mid, "class": cls, "model": desc, "ifc_file": "", "sha256": "",
                        "measured_by": "", "date": "", "tool": "",
                        "blind": "confirm: the extractor output was not seen before measuring (yes/no)",
                        "scope": EVERYTHING if cls == "authored" else DEFAULT_PUBLIC,
                        "scope_fixed_on": "",
                        "notes": ""}
                meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8", newline="\n")
            print(f"template {csv_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
