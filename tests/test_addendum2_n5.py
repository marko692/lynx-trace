"""Addendum 2, N5: development and held-out models (B7)."""
from __future__ import annotations

import json
import subprocess
import sys

from conftest import ROOT

from lynxtrace import benchmark
from lynxtrace.scope import DEFAULT_PUBLIC


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)


def test_final_refuses_here_and_extracts_no_heldout_model(tmp_path):
    p = subprocess.run([sys.executable, "-m", "lynxtrace.cli", "benchmark", "run", "--final", "--runs", "1"],
                       capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 1 and "refusing --final" in p.stderr
    assert not (ROOT / "results" / "public_heldout").exists()
    assert not list((ROOT / "results").glob("**/P09*")) and not list((ROOT / "results").glob("**/P10*"))


def test_final_guard_needs_clean_tree_and_tag(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "user.name", "test")
    (repo / "a.txt").write_text("a", encoding="utf-8")
    git(repo, "add", "a.txt")
    git(repo, "commit", "-q", "-m", "a")
    ok, why, _ = benchmark.final_guard(repo)
    assert not ok and "definitions-frozen" in why
    git(repo, "tag", "definitions-frozen")
    ok, why, info = benchmark.final_guard(repo)
    assert ok and info["commit"] == info["tag_commit"]
    (repo / "b.txt").write_text("b", encoding="utf-8")
    ok, why, _ = benchmark.final_guard(repo)
    assert not ok and "dirty" in why


def test_heldout_models_are_skipped_unless_final(tmp_path):
    for cls in ("public", "public_heldout"):
        d = tmp_path / "benchmark" / cls
        d.mkdir(parents=True)
        (d / f"{cls}.ifc").write_bytes(b"not opened")
    assert [m[0] for m in benchmark.models(tmp_path)] == ["public"]
    assert [m[0] for m in benchmark.models(tmp_path, include_heldout=True)] == ["public", "public_heldout"]


def test_heldout_log_marks_first_run_and_repeats(tmp_path):
    d = tmp_path / "benchmark" / "public_heldout"
    d.mkdir(parents=True)
    f = d / "P09_x.ifc"
    f.write_bytes(b"held-out bytes")
    found = [("public_heldout", "P09_x", f)]
    info = {"commit": "c0ffee", "tag_commit": "c0ffee"}
    benchmark._log_heldout(tmp_path, info, found)
    benchmark._log_heldout(tmp_path, info, found)
    log = (tmp_path / "results" / "HELDOUT_LOG.md").read_text(encoding="utf-8")
    assert log.count("| first |") == 1 and log.count("| repeat |") == 1


def test_heldout_templates_and_candidates():
    for mid in ("P09", "P10"):
        meta = json.loads((ROOT / "benchmark" / "ground_truth" / "public_heldout" / f"{mid}.meta.json")
                          .read_text(encoding="utf-8"))
        assert meta["scope"] == DEFAULT_PUBLIC and not meta["measured_by"]
    cand = (ROOT / "benchmark" / "public_heldout" / "CANDIDATES.md").read_text(encoding="utf-8")
    assert sum(1 for line in cand.splitlines() if line.startswith("| C")) >= 4
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "benchmark/public_heldout/*" in ignore


def test_results_label_development_models():
    md = (ROOT / "results" / "RESULTS.md").read_text(encoding="utf-8")
    assert "development models" in md and "held-out" in md
