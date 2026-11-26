"""M3: slabs and façade segments, beyond the ground-truth values."""
from __future__ import annotations

import pytest

from synthetic_cache import result


def codes(doc):
    return {w["code"] for w in doc["log"]["warnings"]}


def test_slab_with_quantity_set_cross_check_is_high():
    sl = result("S2")[0]["storeys"][1]["slab"]
    assert sl["thickness"]["confidence"] == "high"
    assert "cross-checked against Qto_SlabBaseQuantities" in sl["area"]["method"]


def test_slab_without_quantity_set_is_medium():
    for name in ("S1", "S2_ifc2x3"):
        sl = result(name)[0]["storeys"][0]["slab"]
        assert sl["thickness"]["confidence"] == "medium", name
        assert "no quantity-set cross-check" in sl["thickness"]["method"]


def test_untyped_slabs_are_included_with_medium_confidence():
    doc = result("S2_untyped")[0]
    assert doc["storeys"][0]["slab"]["outline"]["confidence"] == "medium"
    assert "SLAB_UNTYPED" in codes(doc)


def test_landing_slab_is_excluded_and_the_hole_stays_open():
    doc, f = result("S3")
    st2 = doc["storeys"][1]["slab"]
    assert st2["holes"]["value"] == {"count": 1, "area": 18.0}
    landing = [s.GlobalId for s in f.by_type("IfcSlab") if s.PredefinedType == "LANDING"]
    assert landing and not set(landing) & set(st2["outline"]["evidence"])


def test_split_slabs_give_one_outline_with_four_or_more_corners():
    for name, corners in (("S2_split", 4), ("S4_split", 4)):
        doc = result(name)[0]
        for st in doc["storeys"]:
            assert len(st["slab"]["outline"]["value"]) == corners, name
            assert len(st["slab"]["outline"]["evidence"]) in (2, 3)


def test_outline_is_counter_clockwise_and_starts_lowest():
    ring = result("S4")[0]["storeys"][0]["slab"]["outline"]["value"]
    a = sum(ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1]
            for i in range(len(ring)))
    assert a > 0
    assert ring[0] == [0.0, 0.0]


def test_walls_without_is_external_support_with_medium_confidence():
    doc = result("S2_noext")[0]
    segs = doc["storeys"][0]["facade_segments"]
    short = [s for s in segs if s["length"] == pytest.approx(12.0)]
    assert all(s["wall_coverage"] == pytest.approx(1.0) for s in short)
    assert all(s["confidence"] == "medium" for s in short)
    long = [s for s in segs if s["length"] == pytest.approx(24.0)]
    assert all(s["confidence"] == "high" for s in long)  # curtain walls need no IsExternal


def test_curtain_wall_made_of_parts_supports_its_segment():
    doc, f = result("S4")
    seg = [s for s in doc["storeys"][0]["facade_segments"] if s["azimuth"] == pytest.approx(25.0)][0]
    assert seg["wall_coverage"] == pytest.approx(1.0) and seg["offset_slab_to_wall"] == pytest.approx(0.2)
    classes = {f.by_guid(g).is_a() for g in seg["evidence"]}
    assert {"IfcCurtainWall", "IfcPlate", "IfcMember"} <= classes


def test_segment_without_wall_has_null_offset_with_reason():
    doc = result("S3")[0]
    for st in doc["storeys"]:
        for s in st["facade_segments"]:
            if s["offset_slab_to_wall"] is None:
                assert s["wall_coverage"] == 0.0 and s["reasons"]["offset_slab_to_wall"]


def test_facade_plane_and_height():
    seg = result("S2")[0]["storeys"][2]["facade_segments"][0]
    assert seg["plane"]["origin"] == [0.0, 0.0, 6.6]
    assert seg["plane"]["normal"] == [0.0, -1.0, 0.0]
    assert seg["height"] == 3.3


def test_footprint_rotation_follows_true_north_and_rotation():
    assert result("S2")[0]["building"]["footprint"]["rotation"]["value"] == pytest.approx(90.0)
    assert result("S2_north30")[0]["building"]["footprint"]["rotation"]["value"] == pytest.approx(120.0)
    assert result("S2_rot17")[0]["building"]["footprint"]["rotation"]["value"] == pytest.approx(73.0)
