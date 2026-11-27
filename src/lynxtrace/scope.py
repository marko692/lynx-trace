"""Declared scope of a ground-truth file (addendum 2, B5; QUESTIONS.md Q63 to Q65).

Every `<ID>.meta.json` declares what was measured, before measuring:

    "scope": {
      "building": true,                 # building, project and site values
      "storeys": true,                  # storey and slab values
      "columns": true,
      "facade_segments": "all" | "none" | [1, 5],          # storeys whose façade segments are measured
      "facade_planes": "all" | "none" | "containing measured segments",
      "existing_openings": "all" | "none" | {"storey": 1, "facade": [x1, y1, x2, y2]}
    },
    "scope_fixed_on": "2026-11-27"

The evaluator rejects rows outside the scope (listed, not evaluated), counts unmatched extractor
items only inside it, and takes completeness denominators from it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

EVERYTHING = {"building": True, "storeys": True, "columns": True, "facade_segments": "all",
              "facade_planes": "all", "existing_openings": "all"}
DEFAULT_PUBLIC = {
    "building": True, "storeys": True, "columns": True,
    "facade_segments": ["<index of the ground storey, the one with the main entrance>",
                        "<index of the highest storey that has a floor slab>"],
    "facade_planes": "containing measured segments",
    "existing_openings": {"storey": "<the lower of the two storeys above>",
                          "facade": ["<x1>", "<y1>", "<x2>", "<y2>"]},
}
OPENING_FACADE_DIST = 0.5  # an opening belongs to the declared façade within this distance of its line


@dataclass
class Scope:
    building: bool = True
    storeys: bool = True
    columns: bool = True
    segments: object = "all"  # "all", "none" or a set of storey keys ("1", "5")
    planes: str = "all"  # "all", "none" or "containing"
    openings: object = "all"  # "all", "none" or (storey key, (x1, y1, x2, y2))
    fixed: bool = True
    problem: str = ""

    # -------------------------------------------------------------------------------------
    @classmethod
    def from_meta(cls, meta: dict | None):
        """None when the metadata declares no scope; a Scope with fixed=False when it has placeholders."""
        if not meta or "scope" not in meta:
            return None
        raw = meta["scope"] or {}
        s = cls()
        try:
            s.building = bool(raw.get("building", False))
            s.storeys = bool(raw.get("storeys", False))
            s.columns = bool(raw.get("columns", False))
            seg = raw.get("facade_segments", "none")
            s.segments = seg if seg in ("all", "none") else {str(int(x)) for x in seg}
            pl = raw.get("facade_planes", "none")
            s.planes = {"all": "all", "none": "none", "containing measured segments": "containing"}[pl]
            op = raw.get("existing_openings", "none")
            if op in ("all", "none"):
                s.openings = op
            else:
                s.openings = (str(int(op["storey"])), tuple(float(v) for v in op["facade"]))
            if not str(meta.get("scope_fixed_on", "")).strip():
                raise ValueError("scope_fixed_on is empty")
        except (ValueError, TypeError, KeyError) as exc:
            s.fixed = False
            if "<" in str(raw):
                s.problem = "scope not fixed yet: the metadata still holds placeholders"
            elif not str(meta.get("scope_fixed_on", "")).strip():
                s.problem = "scope not fixed yet: scope_fixed_on is empty"
            else:
                s.problem = f"scope not valid: {exc}"
        return s

    # -------------------------------------------------------------------------------------
    def segment_storey(self, sk: str) -> bool:
        return self.segments == "all" or (isinstance(self.segments, set) and sk in self.segments)

    def opening_in(self, sk: str, x: float, y: float) -> bool:
        if self.openings == "all":
            return True
        if self.openings == "none":
            return False
        st, (x1, y1, x2, y2) = self.openings
        if sk != st:
            return False
        L = math.hypot(x2 - x1, y2 - y1)
        if L == 0:
            return False
        t = max(0.0, min(1.0, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / L ** 2))
        return math.hypot(x - (x1 + t * (x2 - x1)), y - (y1 + t * (y2 - y1))) <= OPENING_FACADE_DIST

    def row_in(self, r: dict) -> bool:
        p, sk = r["parameter"], r.get("storey", "")
        head = p.split(".")[0]
        if head in ("building", "project", "site"):
            return self.building
        if head in ("storey", "slab"):
            return self.storeys
        if head == "column":
            return self.columns
        if p in ("facade.plane", "facade.plane.length"):
            return self.planes != "none"
        if p.startswith("facade.existing_opening"):
            try:
                return self.opening_in(sk, float(r["x1"]), float(r["y1"]))
            except (TypeError, ValueError):
                return False
        if p.startswith("facade."):
            return self.segment_storey(sk)
        return False

    def describe(self) -> str:
        if not self.fixed:
            return self.problem
        if (self.building and self.storeys and self.columns and self.segments == "all" and self.planes == "all"
                and self.openings == "all"):
            return "everything"
        parts = [n for n, on in (("building", self.building), ("storeys", self.storeys), ("columns", self.columns))
                 if on]
        if self.segments == "all":
            parts.append("façade segments of every storey")
        elif isinstance(self.segments, set) and self.segments:
            parts.append("façade segments of storeys " + ", ".join(sorted(self.segments, key=int)))
        if self.planes == "all":
            parts.append("every façade plane")
        elif self.planes == "containing":
            parts.append("façade planes containing those segments")
        if self.openings == "all":
            parts.append("every existing opening")
        elif isinstance(self.openings, tuple):
            st, f = self.openings
            parts.append(f"existing openings of storey {st} on the façade ({f[0]:.2f}, {f[1]:.2f})-({f[2]:.2f}, {f[3]:.2f})")
        return "; ".join(parts) if parts else "nothing"
