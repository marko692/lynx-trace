"""Addendum 1: façade openings per segment and façade planes across storeys."""
from __future__ import annotations

import pytest

from synthetic_cache import result


def test_opening_object_on_every_segment():
    doc = result("S2")[0]
    for st in doc["storeys"]:
        for s in st["facade_segments"]:
            op = s["opening"]
            assert op["length"] == s["length"] and op["floor_to_floor"] == s["height"]
            assert op["area"] == pytest.approx(op["length"] * op["clear_height"], abs=0.01)
            assert len(op["evidence"]) == 2


def test_clear_height_is_floor_to_floor_minus_slab_above():
    doc, f = result("S2")
    st1 = doc["storeys"][0]["facade_segments"][0]["opening"]
    assert st1["clear_height"] == pytest.approx(3.3 - 0.25)
    top = doc["storeys"][3]["facade_segments"][0]["opening"]
    assert top["clear_height"] == pytest.approx(3.3 - 0.30)
    assert f.by_guid(top["evidence"][1]).is_a() == "IfcRoof"
    assert "IfcRoof" in top["method"]


def test_terrace_roof_is_the_slab_above_the_setback_strip():
    doc, f = result("S4_setback")
    west4 = [s for s in doc["storeys"][3]["facade_segments"] if s["azimuth"] == pytest.approx(270.0)][0]
    assert west4["opening"]["clear_height"] == pytest.approx(3.4 - 0.28)
    upper = f.by_guid(west4["opening"]["evidence"][1])
    assert upper.is_a() == "IfcRoof" and upper.Name == "Terrace"


def test_storey_totals():
    st = result("S2")[0]["storeys"][0]["facade"]
    assert st["total_length"]["value"] == pytest.approx(72.0)
    assert st["total_opening_area"]["value"] == pytest.approx(72.0 * 3.05, abs=0.01)


def test_planes_group_segments_across_storeys():
    b = result("S2")[0]["building"]
    planes = b["facade_planes"]
    assert len(planes) == 4
    south = [p for p in planes if p["azimuth"] == pytest.approx(180.0)][0]
    assert south["length"] == pytest.approx(24.0) and south["height"] == pytest.approx(13.2)
    assert south["storey_levels"] == [0.0, 3.3, 6.6, 9.9]
    assert [r["storey_index"] for r in south["segments"]] == [1, 2, 3, 4]
    assert len(south["columns_along"]) == 12 and south["bays"] == [6.0, 6.0]
    assert b["open_facade"]["total_length"]["value"] == pytest.approx(72.0)
    assert b["open_facade"]["total_area"]["value"] == pytest.approx(72.0 * 13.2, abs=0.01)


def test_setback_gives_a_shorter_member_and_a_new_plane():
    planes = result("S4_setback")[0]["building"]["facade_planes"]
    assert len(planes) == 5
    south = [p for p in planes if p["azimuth"] == pytest.approx(180.0)][0]
    assert south["length"] == pytest.approx(32.0) and len(south["segments"]) == 6
    west = sorted((p for p in planes if p["azimuth"] == pytest.approx(270.0)), key=lambda p: p["origin"][0])
    assert [round(p["height"], 3) for p in west] == [13.8, 6.8]
    assert west[1]["origin"][0] == pytest.approx(4.0)
    assert west[1]["storey_levels"] == [13.8, 17.2]


def test_plane_evidence_and_confidence_come_from_members():
    doc = result("S2_noext")[0]
    for p in doc["building"]["facade_planes"]:
        member_conf = [doc["storeys"][r["storey_index"] - 1]["facade_segments"][r["segment_position"]]["confidence"]
                       for r in p["segments"]]
        order = {"high": 2, "medium": 1, "low": 0}
        assert p["confidence"] == min(member_conf, key=order.get)
