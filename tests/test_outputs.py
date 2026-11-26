"""Cross-cutting output checks (spec section 12): schema, evidence, determinism, invariance."""
from __future__ import annotations

import subprocess
import sys

import pytest

from conftest import ROOT
from synthetic_cache import FIXTURES, SYN, result

from lynxtrace import evidence, output


@pytest.mark.parametrize("name", FIXTURES)
def test_output_validates_against_schema(name):
    doc, _ = result(name)
    assert output.validate(doc) == []


@pytest.mark.parametrize("name", FIXTURES)
def test_every_evidence_global_id_resolves(name):
    doc, f = result(name)
    assert evidence.unresolved_evidence(doc, f) == []
    n = sum(1 for _ in evidence.iter_evidence(doc))
    assert n > 0


@pytest.mark.parametrize("name", FIXTURES)
def test_every_non_null_value_has_evidence_and_every_null_a_reason(name):
    doc, _ = result(name)

    def walk(node, path):
        if isinstance(node, dict):
            if "value" in node and "evidence" in node:
                if node["value"] is None:
                    assert node.get("reason"), f"{path}: null without reason"
                else:
                    assert node["evidence"], f"{path}: value without evidence"
                    assert node.get("method") and node.get("confidence"), path
                return
            for k, v in node.items():
                if k != "log":
                    walk(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")
    walk(doc, "$")


def test_deterministic_runs_are_byte_identical(tmp_path):
    exe = [sys.executable, "-m", "lynxtrace.cli"]
    for name in ("S2", "S4_rot17"):
        outs = []
        for k in range(2):
            out = tmp_path / f"{name}_{k}.json"
            subprocess.run(exe + ["extract", str(SYN / f"{name}.ifc"), "--out", str(out), "--deterministic"],
                           check=True, capture_output=True, cwd=ROOT)
            outs.append(out.read_bytes())
        assert outs[0] == outs[1], name
        assert b'"timestamp"' not in outs[0] and b'"timings"' not in outs[0]


def test_non_deterministic_run_records_timestamp_and_timings(tmp_path):
    out = tmp_path / "S1.json"
    subprocess.run([sys.executable, "-m", "lynxtrace.cli", "extract", str(SYN / "S1.ifc"), "--out", str(out)],
                   check=True, capture_output=True, cwd=ROOT)
    import json
    log = json.loads(out.read_text(encoding="utf-8"))["log"]
    assert "timestamp" in log and "total" in log["timings"]


# --- invariance: rotation, translation, units and true north give the same dimensions --------
def _dimensions(doc):
    b = doc["building"]
    out = {"height": b["height"]["value"], "count": b["storey_count"]["value"],
           "fp_len": b["footprint"]["length"]["value"], "fp_wid": b["footprint"]["width"]["value"]}
    for st in doc["storeys"]:
        i = st["index"]
        out[f"{i}.elev"] = st["elevation"]["value"]
        out[f"{i}.f2f"] = st["floor_to_floor"]["value"]
        for k in ("area", "gross_area", "length", "width", "thickness"):
            out[f"{i}.{k}"] = st["slab"][k]["value"]
        out[f"{i}.segments"] = sorted(round(s["length"], 3) for s in st["facade_segments"])
        out[f"{i}.coverage"] = sorted(round(s["wall_coverage"], 4) for s in st["facade_segments"])
        out[f"{i}.offset"] = sorted(round(s["offset_slab_to_wall"], 3) for s in st["facade_segments"]
                                    if s["offset_slab_to_wall"] is not None)
        out[f"{i}.columns"] = sorted((round(c["base_z"], 3), round(c["top_z"], 3), tuple(c["section"]))
                                     for c in st["columns"])
        out[f"{i}.clear"] = sorted(round(s["opening"]["clear_height"], 3) for s in st["facade_segments"])
        out[f"{i}.opening_area"] = st["facade"]["total_opening_area"]["value"]
        out[f"{i}.facade_length"] = st["facade"]["total_length"]["value"]
    out["open_length"] = b["open_facade"]["total_length"]["value"]
    out["open_area"] = b["open_facade"]["total_area"]["value"]
    out["planes"] = sorted((round(p["length"], 3), round(p["height"], 3), len(p["segments"]),
                            tuple(round(x, 3) for x in p["bays"])) for p in b["facade_planes"])
    return out


@pytest.mark.parametrize("base", ["S2", "S4"])
@pytest.mark.parametrize("variant", ["rot17", "mm", "north30"])
def test_invariance_of_dimensions(base, variant):
    a = _dimensions(result(base)[0])
    b = _dimensions(result(f"{base}_{variant}")[0])
    assert a.keys() == b.keys()
    for k in a:
        if isinstance(a[k], float):
            assert b[k] == pytest.approx(a[k], abs=0.0015 if "area" not in k else 0.015), k
        else:
            assert a[k] == b[k], k
