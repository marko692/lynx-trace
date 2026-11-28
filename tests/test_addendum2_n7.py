"""Addendum 2, N7: the Shoulds (B1 inferred roof slabs and inclined floor slabs, B5 second measurer,
B8 windows and doors attached by geometry)."""
from __future__ import annotations

import ifcopenshell
import pytest

from synthetic_cache import SYN, result
from test_robustness import codes, run

from lynxtrace import geometry as G


# ---------------------------------------------------------------------------------- B1 Shoulds
def test_untyped_pitched_slabs_are_inferred_roof_slabs():
    doc, f = result("S5_roof_slabs_untyped")
    typed, _ = result("S5_roof_slabs")
    attic, ref = doc["storeys"][1], typed["storeys"][1]
    assert [w["code"] for w in doc["log"]["warnings"]].count("SLAB_INFERRED_ROOF") == 2
    assert len(attic["roof_slabs"]) == 2 and all(r.get("inferred") is True for r in attic["roof_slabs"])
    assert not any("inferred" in r for r in ref["roof_slabs"])
    for k in ("outline", "area", "gross_area", "length", "width", "thickness"):
        assert attic["slab"][k]["value"] == ref["slab"][k]["value"], k
    assert attic["slab"]["outline"]["confidence"] == "medium"
    assert doc["building"]["storey_count"]["value"] == 2
    assert doc["building"]["height"]["value"] == typed["building"]["height"]["value"]


def test_flat_untyped_slabs_are_not_inferred_roofs():
    doc = result("S2_untyped")[0]
    assert "SLAB_INFERRED_ROOF" not in codes(doc)
    assert all(not st["roof_slabs"] for st in doc["storeys"])


def test_top_surface_share_ignores_the_underside_and_vertical_faces():
    _, f = result("S5_roof_slabs")
    doc = result("S5_roof_slabs")[0]
    meshes = G.load_meshes(f, [f.by_guid(r["global_id"]) for r in doc["storeys"][1]["roof_slabs"]])
    for m in meshes.values():
        assert G.top_inclined_share(m, G.plan_area(m), 5.0) == pytest.approx(1.0)
        assert G.top_inclined_share(m, G.plan_area(m), 36.0) == 0.0  # the roof pitch is 35 degrees
    floor = [s for s in f.by_type("IfcSlab") if s.PredefinedType == "FLOOR"][0]
    m = G.load_meshes(f, [floor])[floor.GlobalId]
    assert G.top_inclined_share(m, G.plan_area(m), 1.0) == 0.0


@pytest.mark.parametrize("retype,expect_null", [(2, True), (1, False)])
def test_inclined_floor_slab_has_no_thickness(tmp_path, retype, expect_null):
    """The S5 roof slabs retyped FLOOR are inclined floor slabs (2 x 49.5 m2 against a flat 76.44 m2 slab)."""
    f = ifcopenshell.open(str(SYN / "S5_roof_slabs.ifc"))
    for s in [s for s in f.by_type("IfcSlab") if s.PredefinedType == "ROOF"][:retype]:
        s.PredefinedType = "FLOOR"
    doc = run(f, tmp_path)
    t = doc["storeys"][1]["slab"]["thickness"]
    assert "SLAB_INCLINED" in codes(doc)
    if expect_null:
        assert t["value"] is None and "inclined" in t["reason"]
    else:
        assert t["value"] == pytest.approx(0.2) and t["confidence"] == "medium"
        assert "inclined top surface left out" in t["method"]


# ---------------------------------------------------------------------------------- B5 Should
def _rows(name):
    from lynxtrace import evaluate
    from synthetic_cache import GT
    return [r for r in evaluate.read_ground_truth(GT / f"{name}.csv") if (r.get("value") or "").strip()
            or r["parameter"] == "column"]


def test_two_measurers_are_compared_row_by_row():
    from lynxtrace.evaluate import compare_humans
    first = _rows("S2")
    second = [dict(r) for r in first]
    seg = next(r for r in second if r["parameter"] == "facade.segment")
    seg["x1"] = str(float(seg["x1"]) + 0.2)  # moved 0.2 m: still the same segment
    seg["value"] = str(float(seg["value"]) - 0.004)  # 4 mm shorter
    height = next(r for r in second if r["parameter"] == "building.height")
    height["value"] = str(float(height["value"]) + 0.002)
    second.remove(next(r for r in second if r["parameter"] == "facade.azimuth"))
    h = compare_humans(first, second)
    assert h.only_first == 1 and h.only_second == 0
    assert len(h.checks) == len(first) - 1
    failed = {(c.parameter, round(c.deviation, 3)) for c in h.checks if not c.passed}
    assert failed == {("facade.segment", 4.0), ("building.height", 2.0)}
    assert max(h.deviations("mm")) == pytest.approx(4.0)


def test_results_show_human_to_human_beside_extractor_to_human(tmp_path):
    import json
    from test_evaluate import _mini_tree
    from synthetic_cache import GT
    from lynxtrace.report_results import write_results
    t = _mini_tree(tmp_path, {"S1": result("S1")[0]})
    gt = t / "benchmark" / "ground_truth" / "synthetic"
    text = (gt / "S1.csv").read_text(encoding="utf-8")
    assert "building.height,,,,,,3.300000,m," in text
    (gt / "S1.second.csv").write_text(text.replace("building.height,,,,,,3.300000,m,", "building.height,,,,,,3.305000,m,"),
                                      encoding="utf-8")
    meta = json.loads((GT / "S1.meta.json").read_text(encoding="utf-8"))
    (gt / "S1.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (gt / "S1.second.meta.json").write_text(json.dumps({**meta, "measured_by": "second architect"}), encoding="utf-8")
    summary = write_results(t / "results", t / "benchmark" / "ground_truth", t / "results" / "RESULTS.md")
    md = (t / "results" / "RESULTS.md").read_text(encoding="utf-8")
    row = next(line for line in md.splitlines() if line.startswith("| S | S1 |"))
    cells = [c.strip() for c in row.strip("|").split("|")]
    n = int(cells[2])
    assert cells[3] == "0 / 0" and cells[4] == f"{n - 1} of {n}"
    assert cells[5].endswith("5.000 mm") and "mm" in cells[7]
    assert "same measurer" not in md
    assert summary["failing_checks"] == 0  # a disagreement between humans is not a failing check


def test_no_second_measurement_is_said_plainly(tmp_path):
    from test_evaluate import _mini_tree
    from lynxtrace.report_results import write_results
    t = _mini_tree(tmp_path, {"S1": result("S1")[0]})
    write_results(t / "results", t / "benchmark" / "ground_truth", t / "results" / "RESULTS.md")
    assert "None yet: no model has a second measurement" in (t / "results" / "RESULTS.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------------- B8 Should
def _openings(doc):
    return [o for st in doc["storeys"] for s in st["facade_segments"] for o in s["existing_openings"]]


def test_windows_and_doors_with_a_host_wall_say_so():
    ops = _openings(result("S1")[0])
    assert len(ops) == 3 and {o["attached_by"] for o in ops} == {"host wall"}
    assert {o["confidence"] for o in ops} == {"high"}


def test_windows_without_a_host_wall_are_attached_by_geometry(tmp_path):
    f = ifcopenshell.open(str(SYN / "S1.ifc"))
    for rel in list(f.by_type("IfcRelFillsElement")):
        f.remove(rel)
    doc = run(f, tmp_path)
    ops, ref = _openings(doc), _openings(result("S1")[0])
    assert [o["global_id"] for o in ops] == [o["global_id"] for o in ref]
    for o, r in zip(ops, ref):
        assert o["attached_by"] == "geometry" and o["confidence"] == "medium"
        assert o["evidence"] == [o["global_id"]]
        assert (o["position"], o["width"], o["sill_height"], o["height"]) == \
               (r["position"], r["width"], r["sill_height"], r["height"])
    v = doc["storeys"][0]["facade"]["existing_openings"]["value"]
    assert v == {"windows_in_band": 2, "doors_in_band": 1, "windows_attached": 2, "doors_attached": 1}


def test_geometric_attachment_needs_the_centre_near_the_line(tmp_path, monkeypatch):
    from lynxtrace import tolerances as T
    monkeypatch.setattr(T, "OPENING_ATTACH_DIST", 0.1)  # the S1 centres lie 0.125 m from the slab edge
    f = ifcopenshell.open(str(SYN / "S1.ifc"))
    for rel in list(f.by_type("IfcRelFillsElement")):
        f.remove(rel)
    doc = run(f, tmp_path)
    assert _openings(doc) == []
    assert doc["storeys"][0]["facade"]["existing_openings"]["value"]["windows_in_band"] == 2
