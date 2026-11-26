"""M7: the static HTML plan report is one self-contained file with inline SVG."""
from __future__ import annotations

import re
import subprocess
import sys

from conftest import ROOT
from synthetic_cache import SYN, result

from lynxtrace.report import render


def test_report_is_self_contained_with_one_plan_per_storey():
    doc = result("S3")[0]
    page = render(doc)
    assert page.startswith("<!doctype html>")
    assert not re.search(r"(src|href)\s*=\s*['\"]?https?:", page)
    assert "<script" not in page and "@import" not in page
    assert page.count("<svg") == len(doc["storeys"]) == 5
    for st in doc["storeys"]:
        assert st["name"] in page
    assert "spans 2 storeys" in page and "circular" in page


def test_report_escapes_text():
    doc = result("S1")[0]
    doc = {**doc, "source": {**doc["source"], "file": "<b>x</b>.ifc"}}
    page = render(doc)
    assert "<b>x</b>" not in page and "&lt;b&gt;x&lt;/b&gt;" in page


def test_extract_writes_report_and_3dm(tmp_path):
    out = tmp_path / "s2.json"
    p = subprocess.run([sys.executable, "-m", "lynxtrace.cli", "extract", str(SYN / "S2.ifc"), "--out", str(out),
                        "--deterministic", "--report", str(tmp_path / "s2.html"), "--3dm", str(tmp_path / "s2.3dm")],
                       capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr
    assert (tmp_path / "s2.html").stat().st_size > 10000
    assert (tmp_path / "s2.3dm").stat().st_size > 10000
