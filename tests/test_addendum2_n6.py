"""Addendum 2, N6: report and reader (B8)."""
from __future__ import annotations

import re

import ifcopenshell
import ifcopenshell.guid
import pytest

from synthetic_cache import SYN, result
from test_robustness import codes, run

from lynxtrace.report import render


def test_no_unit_after_dimensionless_values():
    page = render(result("S2")[0])
    row = re.search(r"<th>storey count</th><td class=num>([^<]*)</td>", page).group(1)
    assert row.strip() == "4"
    row = re.search(r"<th>true north</th><td class=num>([^<]*)</td>", page).group(1)
    assert not row.strip().endswith(" 1")


def test_plan_shows_roof_slabs_dashed_and_unjoined_slabs_grey():
    assert "stroke-dasharray" in render(result("S5_roof_slabs")[0])
    page = render(result("S6_split_slabs")[0])
    assert "not joined: beyond an external wall" in page and "#9aa3b2" in page


def test_window_and_door_counts_per_storey():
    v = result("S1")[0]["storeys"][0]["facade"]["existing_openings"]["value"]
    assert v == {"windows_in_band": 2, "doors_in_band": 1, "windows_attached": 2, "doors_attached": 1}
    v = result("S2")[0]["storeys"][0]["facade"]["existing_openings"]["value"]
    assert v == {"windows_in_band": 0, "doors_in_band": 0, "windows_attached": 0, "doors_attached": 0}


@pytest.mark.parametrize("width,conf", [(0.25, "high"), (0.35, "low")])
def test_ifc2x3_slab_quantities_are_cross_checked(tmp_path, width, conf):
    f = ifcopenshell.open(str(SYN / "S2_ifc2x3.ifc"))
    oh = f.by_type("IfcOwnerHistory")[0]
    for slab in f.by_type("IfcSlab"):
        q = f.create_entity("IfcElementQuantity", GlobalId=ifcopenshell.guid.new(), OwnerHistory=oh,
                            Name="BaseQuantities", Quantities=[
                                f.create_entity("IfcQuantityLength", Name="NominalWidth", LengthValue=width),
                                f.create_entity("IfcQuantityArea", Name="GrossArea", AreaValue=288.0),
                                f.create_entity("IfcQuantityArea", Name="NetArea", AreaValue=288.0)])
        f.create_entity("IfcRelDefinesByProperties", GlobalId=ifcopenshell.guid.new(), OwnerHistory=oh,
                        RelatedObjects=[slab], RelatingPropertyDefinition=q)
    doc = run(f, tmp_path)
    t = doc["storeys"][0]["slab"]["thickness"]
    assert t["confidence"] == conf and "cross-check" in t["method"]
    assert ("QTO_THICKNESS_DISAGREES" in codes(doc)) == (conf == "low")


def test_a_window_on_two_parallel_segments_stays_on_the_nearest():
    from lynxtrace.facades import _one_segment_per_opening
    win = {"global_id": "W", "center": [5.0, 0.4]}
    segs = [{"start": [10.0, 0.5], "end": [0.0, 0.5], "length": 10.0, "existing_openings": [dict(win)]},
            {"start": [0.0, 0.6], "end": [10.0, 0.6], "length": 10.0, "existing_openings": [dict(win)]},
            {"start": [0.0, 0.0], "end": [10.0, 0.0], "length": 10.0, "existing_openings": [dict(win)]}]
    _one_segment_per_opening(segs)
    assert [len(s["existing_openings"]) for s in segs] == [1, 0, 0]
    segs[2]["start"], segs[2]["end"] = [0.0, 0.3], [10.0, 0.3]  # tie at 0.1 m: the first segment keeps it
    segs[1]["existing_openings"] = [dict(win)]
    segs[2]["existing_openings"] = [dict(win)]
    _one_segment_per_opening(segs)
    assert [len(s["existing_openings"]) for s in segs] == [1, 0, 0]
