"""Extract each synthetic fixture once per test session."""
from __future__ import annotations

from functools import lru_cache

from conftest import ROOT

from lynxtrace import evaluate, extract

SYN = ROOT / "benchmark" / "synthetic"
GT = ROOT / "benchmark" / "ground_truth" / "synthetic"
FIXTURES = sorted(p.stem for p in SYN.glob("*.ifc"))


@lru_cache(maxsize=None)
def result(name: str):
    doc, f = extract.extract(SYN / f"{name}.ifc", deterministic=True)
    return doc, f


@lru_cache(maxsize=None)
def ground_truth(name: str):
    return evaluate.read_ground_truth(GT / f"{name}.csv")


def group_of(parameter: str) -> str:
    return evaluate.GROUP[parameter.split(".")[0]]


def checks_for(name: str, group: str):
    doc, _ = result(name)
    rows = [r for r in ground_truth(name) if group_of(r["parameter"]) == group]
    checks, unmatched = evaluate.compare(doc, rows)
    return checks, unmatched


def describe(fails) -> str:
    return "\n".join(f"  {c.parameter} storey={c.storey} {c.key} expected={c.expected} actual={c.actual} "
                     f"-> {c.cause}" for c in fails[:40])
