"""M1: the fixture generator is independent (R7), deterministic, and its files are valid IFC."""
from __future__ import annotations

import ast
import csv
import hashlib
import json
import subprocess
import sys

import ifcopenshell
import ifcopenshell.validate
import jsonschema
import pytest

from conftest import ROOT

GEN = ROOT / "tools" / "make_fixtures.py"
SYN = ROOT / "benchmark" / "synthetic"
GT = ROOT / "benchmark" / "ground_truth" / "synthetic"
FIXTURES = sorted(p.stem for p in SYN.glob("*.ifc"))


def test_generator_never_imports_lynxtrace():
    tree = ast.parse(GEN.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
    assert not any(n == "lynxtrace" or n.startswith("lynxtrace.") for n in names), names
    allowed_roots = {"__future__", "argparse", "copy", "csv", "hashlib", "io", "json", "math", "statistics", "uuid",
                     "dataclasses", "pathlib", "ifcopenshell"}
    assert {n.split(".")[0] for n in names} <= allowed_roots, names


def test_generator_reads_no_ground_truth_or_results():
    text = GEN.read_text(encoding="utf-8")
    assert "open(" not in text.replace("ifcopenshell.open(", "")
    assert "read_text" not in text and "read_bytes(" in text  # only reads back its own IFC for the hash


def test_expected_fixture_set():
    variants = ["mm", "ifc2x3", "north30", "rot17", "split", "proxy", "noext", "nogeo", "noelev", "untyped"]
    expected = ({"S1", "S2", "S3", "S4", "S4_setback", "S5_roof_slabs", "S5_roof_slabs_roofparts", "S5_roof_slabs_untyped", "S6_split_slabs",
                 "S6_split_slabs_noext", "S6_split_slabs_nowall", "S6_split_slabs_balcony", "S6_split_slabs_terrace",
                 "S6_split_slabs_edgestrip", "S6_split_slabs_twoplates"}
                | {f"S2_{v}" for v in variants} | {f"S4_{v}" for v in variants})
    assert set(FIXTURES) == expected


def test_generator_is_deterministic_and_committed_files_are_current(tmp_path):
    subprocess.run([sys.executable, "-I", str(GEN), "--out", str(tmp_path)], check=True, capture_output=True)
    for name in FIXTURES:
        new = (tmp_path / "benchmark" / "synthetic" / f"{name}.ifc").read_bytes()
        assert new == (SYN / f"{name}.ifc").read_bytes(), f"{name}.ifc differs from a fresh generator run"
        for ext in (".csv", ".meta.json"):
            new = (tmp_path / "benchmark" / "ground_truth" / "synthetic" / f"{name}{ext}").read_bytes()
            assert new == (GT / f"{name}{ext}").read_bytes(), f"{name}{ext} differs from a fresh generator run"


@pytest.mark.parametrize("name", FIXTURES)
def test_fixture_is_schema_valid_ifc(name):
    f = ifcopenshell.open(str(SYN / f"{name}.ifc"))
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f, log, express_rules=False)
    assert log.statements == []


@pytest.mark.parametrize("name", FIXTURES)
def test_ground_truth_files_match_fixture(name):
    meta = json.loads((GT / f"{name}.meta.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == hashlib.sha256((SYN / f"{name}.ifc").read_bytes()).hexdigest()
    assert meta["class"] == "synthetic"
    with open(GT / f"{name}.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert rows and list(rows[0].keys()) == ["parameter", "storey", "x1", "y1", "x2", "y2", "value", "unit", "note"]
    params = {r["parameter"] for r in rows}
    assert {"building.height", "storey.elevation", "slab.area", "facade.segment"} <= params


def test_s2_ground_truth_matches_the_specification_example():
    with open(GT / "S2.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    get = {(r["parameter"], r["storey"]): r for r in rows}
    assert float(get[("building.height", "")]["value"]) == pytest.approx(13.2)
    assert float(get[("slab.area", "1")]["value"]) == pytest.approx(288.0)
    seg = [r for r in rows if r["parameter"] == "facade.segment" and r["storey"] == "1"]
    assert any(float(r["x1"]) == 0 and float(r["y1"]) == 0 and float(r["x2"]) == 24 and float(r["y2"]) == 0
               for r in seg)
    cols = [r for r in rows if r["parameter"] == "column" and r["storey"] == "1"]
    assert any(float(r["x1"]) == 6.0 and float(r["y1"]) == 0.3 for r in cols)
    assert len(cols) == 9


@pytest.mark.parametrize("version", ["0.1", "0.2"])
def test_json_schema_is_valid_draft_2020_12(version):
    schema = json.loads((ROOT / "schema" / f"lynxtrace-{version}.schema.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
