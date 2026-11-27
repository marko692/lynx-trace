"""Addendum 2, N3: same result on every operating system (B4)."""
from __future__ import annotations

import copy
import json
import random
import subprocess
import sys

from conftest import ROOT
from synthetic_cache import result

from lynxtrace import geometry as G
from lynxtrace.tolerant import compare_tolerant


def doc(name):
    return json.loads(json.dumps(result(name)[0]))


def test_identical_and_reordered_results_have_no_difference():
    a = doc("S4")
    b = copy.deepcopy(a)
    random.seed(7)
    for st in b["storeys"]:
        random.shuffle(st["columns"])
        st["facade_segments"].reverse()
    random.shuffle(b["building"]["facade_planes"])
    random.shuffle(b["storeys"])
    assert compare_tolerant(a, a) == [] and compare_tolerant(a, b) == []


def test_differences_above_tolerance_are_reported():
    a = doc("S3")
    b = copy.deepcopy(a)
    b["building"]["height"]["value"] += 0.0009  # below 1 mm: not reported
    b["storeys"][0]["columns"][0]["base_z"] += 0.0015  # above 1 mm
    b["storeys"][1]["slab"]["area"]["value"] += 0.02  # above 0.01 m2
    b["storeys"][2]["facade_segments"][0]["azimuth"] += 0.02  # above 0.01 degrees
    b["storeys"][0]["columns"][1]["shape"] = "other"  # a label
    b["storeys"][3]["floor_to_floor"] = {"value": None, "reason": "test", "evidence": []}  # a null
    b["log"]["warnings"].append({"code": "TEST", "message": "", "global_ids": []})  # a count
    kinds = sorted(i["kind"] for i in compare_tolerant(a, b))
    paths = " ".join(i["path"] for i in compare_tolerant(a, b))
    assert "building.height" not in paths
    assert kinds.count("number") >= 2 and "angle" in kinds and "label" in kinds and "null" in kinds
    assert "count" in kinds


def test_compare_tolerance_exit_codes(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    d = doc("S2")
    a.write_text(json.dumps(d), encoding="utf-8")
    d["storeys"][0]["columns"].reverse()
    b.write_text(json.dumps(d), encoding="utf-8")
    run = lambda: subprocess.run([sys.executable, "-m", "lynxtrace.cli", "compare", str(a), str(b), "--tolerance"],
                                 capture_output=True, text=True, cwd=ROOT)
    p = run()
    assert p.returncode == 0 and "0 difference(s)" in p.stdout
    d["storeys"][0]["slab"]["thickness"]["value"] += 0.01
    b.write_text(json.dumps(d), encoding="utf-8")
    p = run()
    assert p.returncode == 4 and "slab.thickness" in p.stdout


def test_sort_keys_ignore_floating_point_noise():
    ring = [(5.0, 1e-7), (10.0, 0.0), (10.0, 4.0), (0.0, 4.0), (0.0, 0.0)]
    # (0, 0) and (5, 1e-7) share the lowest Y at output precision; the lower X wins
    assert G.start_lowest(ring)[0] == (0.0, 0.0)


def test_ci_workflow_runs_three_systems_and_never_fetches_models():
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for needle in ("windows-latest", "ubuntu-latest", "macos-latest", '"3.11"', '"3.12"', "pytest",
                   "make_fixtures.py --out", "diff -r", "benchmark run", "compare_result_sets.py"):
        assert needle in text, needle
    assert "fetch_public_models" not in text and "public_heldout" not in text and "--final" not in text
