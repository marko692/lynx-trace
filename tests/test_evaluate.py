"""M5: evaluation, compare, failure reporting, and the rules R6 and R8."""
from __future__ import annotations

import ast
import copy
import csv
import json
import shutil
import subprocess
import sys

from conftest import ROOT
from synthetic_cache import GT, SYN, result

from lynxtrace import compare, evaluate
from lynxtrace.report_results import TOP_SENTENCE, write_results

EXTRACTOR_MODULES = ["cli", "io", "units", "storeys", "geometry", "slabs", "facades", "columns", "orientation",
                     "geolocation", "evidence", "confidence", "output", "extract", "tolerances"]


def test_extractor_never_reads_ground_truth():
    """Rule R8: no extractor module imports the evaluation code or mentions ground-truth files."""
    for name in EXTRACTOR_MODULES:
        src = (ROOT / "src" / "lynxtrace" / f"{name}.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                mods = [node.module or ""] + [a.name for a in node.names]
                assert not any(m and m.split(".")[-1] in ("evaluate", "report_results", "benchmark") for m in mods
                               if name != "cli"), (name, mods)
        if name != "cli":
            assert "ground_truth" not in src and "ground-truth" not in src.replace("ground-truth protocol", ""), name


def test_ground_truth_templates_are_empty_for_real_models(tmp_path):
    """Rule R6: the template tool writes no values."""
    for cls in ("authored", "public"):
        for p in sorted((ROOT / "benchmark" / "ground_truth" / cls).glob("*.csv")):
            rows = list(csv.DictReader(open(p, newline="", encoding="utf-8")))
            meta = json.loads(p.with_suffix(".meta.json").read_text(encoding="utf-8"))
            if meta.get("measured_by"):
                continue  # a human has filled this one in
            assert all(r["value"] == "" and r["x1"] == "" for r in rows), p.name
    names = {p.stem for p in (ROOT / "benchmark" / "ground_truth" / "authored").glob("*.csv")}
    assert names == {"A01", "A02", "A03", "A04"}
    names = {p.stem for p in (ROOT / "benchmark" / "ground_truth" / "public").glob("*.csv")}
    assert names == {"P05", "P06", "P07", "P08"}


def _mini_tree(tmp_path, docs):
    for cls in ("synthetic", "authored", "public"):
        (tmp_path / "results" / cls).mkdir(parents=True)
        (tmp_path / "benchmark" / "ground_truth" / cls).mkdir(parents=True)
        (tmp_path / "benchmark" / cls).mkdir(parents=True)
    for name, doc in docs.items():
        (tmp_path / "results" / "synthetic" / f"{name}.json").write_text(json.dumps(doc), encoding="utf-8")
        shutil.copy(GT / f"{name.split('-')[0]}.csv", tmp_path / "benchmark" / "ground_truth" / "synthetic" /
                    f"{name}.csv")
        shutil.copy(SYN / f"{name.split('-')[0]}.ifc", tmp_path / "benchmark" / "synthetic" / f"{name}.ifc")
    shutil.copy(ROOT / "benchmark" / "ground_truth" / "public" / "P05.csv",
                tmp_path / "benchmark" / "ground_truth" / "public" / "P05.csv")
    return tmp_path


def test_failing_check_is_reported_with_its_cause(tmp_path):
    doc = copy.deepcopy(result("S1")[0])
    doc["building"]["height"]["value"] = 3.31  # 10 mm too high
    doc["storeys"][0]["facade_segments"].pop()  # one segment missing
    t = _mini_tree(tmp_path, {"S1": doc})
    summary = write_results(t / "results", t / "benchmark" / "ground_truth", t / "results" / "RESULTS.md")
    assert summary["failing_checks"] >= 6
    failures = (t / "results" / "FAILURES.md").read_text(encoding="utf-8")
    assert "building.height" in failures and "outside tolerance (10 mm)" in failures
    assert "no result segment within 0.5 m" in failures
    md = (t / "results" / "RESULTS.md").read_text(encoding="utf-8")
    assert TOP_SENTENCE in md
    assert "not yet measured" in md
    assert (t / "results" / "RESULTS.csv").exists()


def test_missing_ground_truth_says_not_yet_measured(tmp_path):
    t = _mini_tree(tmp_path, {})
    (t / "results" / "public" / "P05_x.json").write_text(json.dumps(result("S1")[0]), encoding="utf-8")
    write_results(t / "results", t / "benchmark" / "ground_truth", t / "results" / "RESULTS.md")
    md = (t / "results" / "RESULTS.md").read_text(encoding="utf-8")
    row = [line for line in md.splitlines() if line.startswith("| P05_x |")][0]
    assert "not yet measured" in row and "self-declared" in row and "template not filled in" in row


def test_expected_null_passes_only_when_null():
    doc = result("S2_nogeo")[0]
    rows = [r for r in evaluate.read_ground_truth(GT / "S2_nogeo.csv") if r["parameter"] == "site.latitude"]
    checks, _ = evaluate.compare(doc, rows)
    assert checks[0].passed
    doc2 = result("S2")[0]
    checks, _ = evaluate.compare(doc2, rows)
    assert not checks[0].passed


def test_compare_same_building_two_ways():
    a, b = result("S2")[0], result("S2_mm")[0]
    rows = compare.compare_documents(a, b)
    diffs = [r["diff"] for r in rows if r["diff"] is not None]
    assert diffs and max(diffs) < 0.0015
    md = compare.to_markdown(rows, "S2.json", "S2_mm.json")
    assert "| facade.length |" in md
    # a rotated copy no longer matches positions: segments and columns are reported as unmatched
    rows = compare.compare_documents(a, result("S2_rot17")[0])
    assert any(r["note"].startswith("no segment in B") for r in rows)


def test_compare_command(tmp_path):
    out_a, out_b = tmp_path / "a.json", tmp_path / "b.json"
    out_a.write_text(json.dumps(result("S2")[0]), encoding="utf-8")
    out_b.write_text(json.dumps(result("S2_ifc2x3")[0]), encoding="utf-8")
    p = subprocess.run([sys.executable, "-m", "lynxtrace.cli", "compare", str(out_a), str(out_b), "--out",
                        str(tmp_path / "c.md")], capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr
    assert (tmp_path / "c.md").read_text(encoding="utf-8").startswith("# Comparison")


def test_results_block_is_copied_into_documents(tmp_path):
    from lynxtrace.benchmark import BEGIN, END, update_results_block
    res = tmp_path / "RESULTS.md"
    res.write_text("# t\n\n**sentence**\n\n## KPI overview\n\n| a | b |\n\n## Class S\n\nother\n", encoding="utf-8")
    doc = tmp_path / "README.md"
    doc.write_text(f"intro\n{BEGIN}\nold\n{END}\nend\n", encoding="utf-8")
    assert update_results_block(doc, res)
    text = doc.read_text(encoding="utf-8")
    assert "| a | b |" in text and "old" not in text and "other" not in text and "**sentence**" in text
    assert text.startswith("intro\n") and text.endswith("end\n")
