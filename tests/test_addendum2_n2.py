"""Addendum 2, N2: one floor plate from several slabs (B2)."""
from __future__ import annotations

import pytest
from shapely.geometry import Polygon, box

from synthetic_cache import result

from lynxtrace import geometry as G
from lynxtrace import plates
from lynxtrace.plates import WallPlan


def codes(doc):
    return {w["code"] for w in doc["log"]["warnings"]}


def test_strips_joints_and_internal_wall_form_one_plate():
    doc, f = result("S6_split_slabs")
    sl = doc["storeys"][0]["slab"]
    assert sl["gross_area"]["value"] == pytest.approx(18 * 6 - 0.03 * 0.2, abs=0.01)
    assert sl["holes"]["value"] == {"count": 1, "area": 1.0}  # the shaft; the 50 mm hole is ignored
    assert "HOLE_IGNORED" in codes(doc)
    j = sl["joined"]["value"]
    assert (j["joints"], j["wall_gaps"], j["largest_gap"]) == (3, 1, 0.2)
    assert [f.by_guid(g).Name for g in j["walls"]] == ["Ground floor wall 5"]
    assert sl["outline"]["confidence"] == "medium"  # slabs_joined_across_wall
    assert len(sl["outline"]["value"]) == 8  # the 30 mm notch stays


def test_porch_beyond_external_wall_stays_separate():
    sl = result("S6_split_slabs")[0]["storeys"][0]["slab"]
    others = sl["outlines_other"]["value"]
    assert len(others) == 1
    assert others[0]["relation"] == "beyond an external wall" and others[0]["area"] == pytest.approx(8.1)


def test_segment_along_a_bridge_lists_the_wall():
    doc, f = result("S6_split_slabs")
    south = doc["storeys"][0]["facade_segments"][0]
    assert south["start"] == [0.0, 0.0] and south["end"] == [15.0, 0.0]
    assert "Ground floor wall 5" in {f.by_guid(g).Name for g in south["evidence"]}


def test_walls_without_is_external_join_with_low_confidence():
    doc = result("S6_split_slabs_noext")[0]
    sl = doc["storeys"][0]["slab"]
    assert sl["joined"]["value"]["wall_gaps"] == 2
    assert "outlines_other" not in sl
    assert sl["outline"]["confidence"] == "low"
    assert "SLAB_JOINED_UNKNOWN_WALL" in codes(doc)


def test_gap_without_wall_is_not_joined():
    sl = result("S6_split_slabs_nowall")[0]["storeys"][0]["slab"]
    assert sl["gross_area"]["value"] == pytest.approx(72.0)
    rel = [(round(o["area"], 2), o["relation"]) for o in sl["outlines_other"]["value"]]
    assert rel == [(34.19, "gap not covered by a wall"), (8.1, "beyond an external wall")]


def _wall(x0, y0, x1, y1, ext):
    return WallPlan("w" * 22, "IfcWall", ext, box(x0, y0, x1, y1), 0.0, 3.0, [])


def _join(polys, walls):
    pts = [c for p in polys for c in p.exterior.coords]
    import numpy as np
    return plates.join(polys, walls, G.VertexIndex(np.array(pts)))


def test_join_unit_cases():
    a, b = box(0, 0, 5, 4), box(5.01, 0, 10, 4)
    p = _join([a, b], [])
    assert len(p.polygons) == 1 and p.polygons[0].area == pytest.approx(40.0, abs=1e-6)
    # a notch in one slab stays
    notched = Polygon([(0, 0), (2, 0), (2, 0.2), (2.03, 0.2), (2.03, 0), (5, 0), (5, 4), (0, 4)])
    p = _join([notched], [])
    assert p.polygons[0].area == pytest.approx(notched.area, abs=1e-9) and not p.bridges
    # a 0.4 m gap: joined only with a wall, never across an external wall
    c = box(5.4, 0, 9, 4)
    assert len(_join([a, c], []).polygons) == 2
    assert len(_join([a, c], [_wall(5, 0, 5.4, 4, False)]).polygons) == 1
    p = _join([a, c], [_wall(5, 0, 5.4, 4, True)])
    # addendum 3, C1 replaces B2's external-wall rule: the wall-gap connection is made, then cut at the wall
    assert len(p.polygons) == 2 and not p.rejected and len(p.cuts) == 1
    assert plates.relation(1, p) == ("beyond an external wall", ["w" * 22])
    # a wall covering less than 80 % of the gap does not justify a bridge
    p = _join([a, c], [_wall(5, 0, 5.4, 2, False)])
    assert len(p.polygons) == 2 and p.rejected[0].reason == "cover"
    # a gap wider than 0.60 m is never bridged
    d = box(5.7, 0, 9, 4)
    p = _join([a, d], [_wall(5, 0, 5.7, 4, False)])
    assert len(p.polygons) == 2 and not p.rejected
