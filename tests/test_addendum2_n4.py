"""Addendum 2, N4: declared scope, derived totals, PRACTICE notes (B5) and the architect pack (B6)."""
from __future__ import annotations

import csv
import json
import subprocess
import sys

import pytest

from conftest import ROOT
from synthetic_cache import GT, result

from lynxtrace import evaluate
from lynxtrace.scope import DEFAULT_PUBLIC, EVERYTHING, Scope


def rows(name):
    return evaluate.read_ground_truth(GT / f"{name}.csv")


def scope_of(raw, date="2026-11-27"):
    return Scope.from_meta({"scope": raw, "scope_fixed_on": date})


def test_scope_parsing():
    assert scope_of(EVERYTHING).describe() == "everything"
    s = Scope.from_meta({"scope": DEFAULT_PUBLIC, "scope_fixed_on": ""})
    assert not s.fixed and "not fixed" in s.describe()
    assert Scope.from_meta({}) is None
    s = scope_of({**EVERYTHING, "facade_segments": [1, 4], "facade_planes": "containing measured segments",
                  "existing_openings": {"storey": 1, "facade": [0, 0, 24, 0]}})
    assert s.fixed and "storeys 1, 4" in s.describe()


def test_synthetic_metadata_declares_everything():
    for p in sorted(GT.glob("*.meta.json")):
        meta = json.loads(p.read_text(encoding="utf-8"))
        assert meta["scope"] == EVERYTHING and meta["scope_fixed_on"], p.name


def test_templates_declare_scope_and_hold_no_totals():
    for cls in ("authored", "public", "public_heldout"):
        for p in sorted((ROOT / "benchmark" / "ground_truth" / cls).glob("*.csv")):
            params = {r["parameter"] for r in csv.DictReader(open(p, newline="", encoding="utf-8"))}
            assert not {p_ for p_ in params if "total" in p_}, p.name
            meta = json.loads(p.with_suffix(".meta.json").read_text(encoding="utf-8"))
            assert "scope" in meta and "scope_fixed_on" in meta
            assert meta["scope"] == (EVERYTHING if cls == "authored" else DEFAULT_PUBLIC)


def test_rows_outside_the_scope_are_rejected_and_extras_counted_inside_only():
    doc = result("S2")[0]
    s = scope_of({**EVERYTHING, "facade_segments": [1, 4], "facade_planes": "containing measured segments",
                  "existing_openings": "none"})
    checks, info = evaluate.compare(doc, rows("S2"), scope=s)
    rej = {r["storey"] for r in info["rejected"] if r["parameter"].startswith("facade.")}
    assert rej == {"2", "3"}
    assert all(c.passed for c in checks)
    # drop the storey 1 segment rows: its extractor segments now count as unmatched inside the scope
    partial = [r for r in rows("S2") if not (r["parameter"].startswith("facade.") and r["storey"] == "1"
                                              and r["parameter"] not in ("facade.plane", "facade.plane.length"))]
    checks, info = evaluate.compare(doc, partial, scope=s)
    assert info["result_segments"] == 4


def test_totals_are_derived_from_the_rows_when_the_scope_covers_them():
    doc = result("S4_setback")[0]
    checks, info = evaluate.compare(doc, rows("S4_setback"), scope=scope_of(EVERYTHING))
    derived = [c for c in checks if c.parameter.endswith("(derived)")]
    names = {c.parameter for c in derived}
    assert names == {"facade.total_length (derived)", "facade.total_opening_area (derived)",
                     "building.open_facade.total_length (derived)", "building.open_facade.total_area (derived)"}
    assert all(c.passed for c in derived)
    s = scope_of({**EVERYTHING, "facade_segments": [1, 6], "facade_planes": "containing measured segments"})
    checks, info = evaluate.compare(doc, rows("S4_setback"), scope=s)
    assert any("open_facade.total_area" in t for t in info["not_evaluated"])
    assert {c.storey for c in checks if c.parameter == "facade.total_length (derived)"} == {"1", "6"}


def test_practice_notes_are_listed_not_failed(tmp_path):
    from test_evaluate import _mini_tree
    from lynxtrace.report_results import write_results
    t = _mini_tree(tmp_path, {"S1": result("S1")[0]})
    p = t / "benchmark" / "ground_truth" / "synthetic" / "S1.csv"
    text = p.read_text(encoding="utf-8").replace(
        "building.height,,,,,,3.300000,m,", "building.height,,,,,,3.300000,m,PRACTICE: I would measure to the parapet")
    p.write_text(text, encoding="utf-8")
    meta = json.loads((GT / "S1.meta.json").read_text(encoding="utf-8"))
    (p.with_suffix(".meta.json")).write_text(json.dumps(meta), encoding="utf-8")
    summary = write_results(t / "results", t / "benchmark" / "ground_truth", t / "results" / "RESULTS.md")
    md = (t / "results" / "RESULTS.md").read_text(encoding="utf-8")
    assert "Definition notes from the measuring architects" in md and "I would measure to the parapet" in md
    assert summary["failing_checks"] == 0
    assert "| S1 | everything |" in md


def test_pack_holds_no_extractor_output(tmp_path):
    out = tmp_path / "pack"
    p = subprocess.run([sys.executable, "-m", "lynxtrace.cli", "benchmark", "pack", "--out", str(out)],
                       capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr
    files = [f for f in out.rglob("*") if f.is_file()]
    names = {f.relative_to(out).as_posix() for f in files}
    assert {"README.txt", "SHA256SUMS.txt", "docs/ground-truth-protocol.md", "docs/authoring-brief.md",
            "docs/definitions.md"} <= names
    assert {"ground_truth/authored/A01.csv", "ground_truth/public/P05.meta.json"} <= names
    for f in files:
        assert f.suffix not in (".html", ".3dm", ".py", ".pyc"), f
        assert f.suffix != ".json" or f.name.endswith(".meta.json"), f
        assert "results" not in f.relative_to(out).parts
    sums = (out / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    assert len(sums) == len(files) - 1  # every file except the list itself
    p = subprocess.run([sys.executable, "-m", "lynxtrace.cli", "benchmark", "pack", "--out", str(out)],
                       capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 1  # refuses a folder that is not empty
