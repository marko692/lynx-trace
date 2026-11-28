"""Addendum 3, N8: external walls separate slab elements however they meet (C1); floor plates of comparable
size and the tie rule (C2)."""
from __future__ import annotations

import numpy as np
import pytest
from shapely.geometry import box

from synthetic_cache import result

from lynxtrace import geometry as G
from lynxtrace import plates
from lynxtrace.plates import WallPlan


def codes(doc):
    return {w["code"] for w in doc["log"]["warnings"]}


def _wall(x0, y0, x1, y1, ext, guid="w"):
    return WallPlan(guid.ljust(22, "w"), "IfcWall", ext, box(x0, y0, x1, y1), 0.0, 3.0, [])


def _join(polys, walls=()):
    pts = [c for p in polys for c in p.exterior.coords]
    return plates.join([(f"s{i}".ljust(22, "x"), p) for i, p in enumerate(polys)], list(walls),
                       G.VertexIndex(np.array(pts)))


# ------------------------------------------------------------------------------------------- C2: tie rule
def test_tie_rule_is_within_one_hundredth_not_rounding():
    a, b = box(0, 0, 2, 5.002), box(10, 0, 12, 5.003)  # 10.004 and 10.006 m2: rounding would put them apart
    p = _join([b, a])
    assert p.polygons[0].area == pytest.approx(10.004) and p.polygons[0].centroid.x == pytest.approx(1.0)
    a, b = box(0, 0, 2, 5.0), box(10, 0, 12, 5.01)  # 10.00 and 10.02 m2: the larger wins
    assert _join([a, b]).polygons[0].centroid.x == pytest.approx(11.0)
    a, b = box(0, 0, 2, 5.0), box(0, 10, 2, 15.0)  # equal, same x: the smaller y wins
    assert _join([b, a]).polygons[0].centroid.y == pytest.approx(2.5)


def test_comparable_size_names_a_rival():
    assert _join([box(0, 0, 2, 5), box(10, 0, 12, 4.5)]).rival is not None  # 90 %
    assert _join([box(0, 0, 2, 5), box(10, 0, 12, 4.45)]).rival is None  # 89 %


def test_two_equal_plates_fixture():
    doc = result("S6_split_slabs_twoplates")[0]
    st = doc["storeys"][0]
    assert "PLATE_NOT_UNIQUE" in codes(doc)
    for k in ("outline", "area", "gross_area", "length", "width", "holes", "joined", "outlines_other"):
        assert st["slab"][k]["confidence"] == "low", k
    assert st["slab"]["thickness"]["confidence"] != "low"  # not derived from the outline
    assert all(s["confidence"] == "low" for s in st["facade_segments"])
    assert max(x for x, _ in st["slab"]["outline"]["value"]) == pytest.approx(8.0)  # the west plate


# ------------------------------------------------------------------------------------------- C1: cuts
def test_touching_slabs_are_cut_only_at_external_walls():
    a, b = box(0, 0, 6, 4), box(0, 4, 6, 5.5)  # a balcony touching along y = 4
    wall = (0, 3.7, 6, 4)  # a wall over the line where they meet, inside a
    assert len(_join([a, b]).polygons) == 1
    assert len(_join([a, b], [_wall(*wall, None)]).polygons) == 1  # no IsExternal: never cuts
    assert len(_join([a, b], [_wall(*wall, False)]).polygons) == 1
    p = _join([a, b], [_wall(*wall, True)])
    assert len(p.polygons) == 2 and len(p.cuts) == 1 and p.cuts[0].kind == "overlap or touch"
    assert plates.relation(1, p) == ("beyond an external wall", ["w" * 22])


def test_edge_strip_under_an_external_wall_stays():
    a, strip = box(0, 0, 6, 4), box(0, 4.01, 6, 4.31)  # 0.3 m strip beyond a 10 mm joint, under the wall
    p = _join([a, strip], [_wall(0, 4.0, 6, 4.3, True)])
    assert len(p.polygons) == 1 and not p.cuts
    assert p.polygons[0].bounds[3] == pytest.approx(4.31)


def test_joint_along_an_external_wall_is_cut_but_joints_away_from_it_are_not():
    s1, s2, terrace = box(0, 0, 3, 4), box(3.01, 0, 6, 4), box(1, 4.01, 5, 6)
    p = _join([s1, s2, terrace], [_wall(-0.3, 4.0, 6.3, 4.3, True)])
    assert len(p.polygons) == 2 and p.polygons[0].area == pytest.approx(24.0, abs=1e-6)
    assert {(c.a, c.b) for c in p.cuts} == {(0, 2), (1, 2)}


def test_a_corner_contact_is_not_a_direct_connection():
    p = _join([box(0, 0, 5, 4), box(5, 4, 10, 8)])
    assert not [c for c in p.connections if c.kind == "overlap or touch"]


def test_cut_count_and_walls_are_reported():
    j = result("S6_split_slabs")[0]["storeys"][0]["slab"]["joined"]["value"]
    assert j["cut_at_external_walls"]["count"] == 1 and len(j["cut_at_external_walls"]["walls"]) == 1
    j = result("S6_split_slabs_noext")[0]["storeys"][0]["slab"]["joined"]["value"]
    assert j["cut_at_external_walls"] == {"count": 0, "walls": []}
    doc = result("S6_split_slabs_balcony")[0]
    assert "SLAB_BEYOND_EXTERNAL_WALL" in codes(doc)
    msg = next(w["message"] for w in doc["log"]["warnings"] if w["code"] == "SLAB_BEYOND_EXTERNAL_WALL")
    assert "6.00 m2" in msg and "8.10 m2" in msg


def test_relation_of_a_zone_behind_an_uncovered_gap_and_a_cut_porch():
    rel = [(round(o["area"], 2), o["relation"])
           for o in result("S6_split_slabs_nowall")[0]["storeys"][0]["slab"]["outlines_other"]["value"]]
    assert rel == [(34.19, "gap not covered by a wall"), (8.1, "beyond an external wall")]


def test_slabs_lying_one_over_the_other_are_never_cut():
    """Q88: no wall can stand between two slabs whose overlap covers most of the smaller one."""
    main, layer = box(0, 0, 6, 4), box(0.5, 3.0, 5.5, 4.0)  # a 5 m2 layer on top of the main slab, at the façade
    wall = _wall(0, 4.0, 6, 4.3, True)
    p = _join([main, layer], [wall])
    assert len(p.polygons) == 1 and not p.cuts
    balcony = box(0, 3.8, 6, 5.5)  # overlaps the main slab only by a 0.2 m strip under the wall
    p = _join([main, balcony], [wall])
    assert len(p.polygons) == 2 and len(p.cuts) == 1
