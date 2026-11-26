"""Unit tests for the geometry helpers (spec section 12)."""
from __future__ import annotations

import math

import numpy as np
import pytest
from shapely.geometry import Polygon

from lynxtrace import geometry as G
from lynxtrace import tolerances as T
from lynxtrace.orientation import azimuth, north_angle


def box_mesh(x0, y0, x1, y1, z0=0.0, z1=1.0, angle=0.0, offset=(0.0, 0.0)):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    pts = [(c * x - s * y + offset[0], s * x + c * y + offset[1]) for x, y in pts]
    verts = np.array([(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts], dtype=float)
    faces = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7],
                      [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    return G.Mesh("0" * 22, "IfcSlab", verts, faces)


def test_plan_shape_of_a_box():
    polys, ok = G.plan_shape([box_mesh(0, 0, 24, 12)])
    assert ok and len(polys) == 1
    assert polys[0].area == pytest.approx(288.0)


def test_plan_shape_keeps_full_precision_on_a_rotated_far_box():
    # 17 degrees, 462 km away: the 0.5 mm snap alone would move vertices by up to 0.25 mm per axis
    m = box_mesh(0, 0, 24, 12, angle=17.0, offset=(462000.0, 101000.0))
    polys, ok = G.plan_shape([m])
    assert ok
    orig = {tuple(np.round(v, 9)) for v in m.verts[:, :2]}
    got = {tuple(np.round(v, 9)) for v in list(polys[0].exterior.coords)}
    assert got <= orig
    assert polys[0].area == pytest.approx(288.0, abs=1e-6)


def test_union_of_split_pieces_is_one_rectangle_after_collinear_merge():
    polys, ok = G.plan_shape([box_mesh(0, 0, 8, 12), box_mesh(8, 0, 16, 12), box_mesh(16, 0, 24, 12)])
    assert len(polys) == 1
    ring = G.merge_collinear(list(polys[0].exterior.coords))
    assert len(ring) == 4
    assert Polygon(ring).area == pytest.approx(288.0)


def test_separate_slabs_give_separate_polygons_sorted_by_area():
    polys, _ = G.plan_shape([box_mesh(0, 0, 2, 2), box_mesh(10, 0, 20, 10)])
    assert [round(p.area, 6) for p in polys] == [100.0, 4.0]


def test_merge_collinear_needs_both_tolerances():
    # a vertex 0.5 mm off a 20 m line, turning by about 0.003 degrees: removed
    assert len(G.merge_collinear([(0, 0), (20, 0.0005), (40, 0), (40, 10), (0, 10)])) == 4
    # a vertex 17 mm off: kept, even though the turn is below 0.1 degrees
    assert len(G.merge_collinear([(0, 0), (20, 0.017), (40, 0), (40, 10), (0, 10)])) == 5
    # a 0.5 mm notch with short edges turns sharply: kept
    assert len(G.merge_collinear([(0, 0), (1, 0), (1, 0.0005), (2, 0.0005), (2, 1), (0, 1)])) == 6


def test_collapse_short_edges():
    ring = [(0, 0), (10, 0), (10, 5), (10.01, 5.0), (10.01, 10), (0, 10)]
    out, n = G.collapse_short_edges(ring)
    assert n == 1
    assert min(math.dist(out[i], out[(i + 1) % len(out)]) for i in range(len(out))) >= T.MIN_FACADE_SEGMENT


def test_start_lowest_and_ccw():
    ring = [(0, 10), (10, 10), (10, 0), (0, 0)]  # clockwise
    r = G.start_lowest(G.ccw(ring))
    assert r[0] == (0, 0) and r[1] == (10, 0)


def test_min_rect_of_rotated_rectangle():
    m = box_mesh(0, 0, 30, 10, angle=25.0)
    polys, _ = G.plan_shape([m])
    rect = G.min_rect(polys[0])
    assert rect.long == pytest.approx(30.0) and rect.short == pytest.approx(10.0)
    ang = math.degrees(math.atan2(rect.direction[1], rect.direction[0])) % 180.0
    assert ang == pytest.approx(25.0)
    assert not rect.ambiguous


def test_min_rect_flags_a_square_as_ambiguous():
    rect = G.min_rect(Polygon([(0, 0), (5, 0), (5, 5.0005), (0, 5.0005)]))
    assert rect.ambiguous


def test_section_at_bottom_of_box():
    m = box_mesh(1, 2, 1.4, 2.4, 0.0, 3.0)
    sec = G.section_at(m, 0.0)
    assert sec.area == pytest.approx(0.16)


def test_azimuth_definition():
    north = (0.0, 1.0)
    assert azimuth((0.0, -1.0), north) == pytest.approx(180.0)
    assert azimuth((1.0, 0.0), north) == pytest.approx(90.0)
    assert azimuth((0.0, 1.0), north) == pytest.approx(0.0)
    assert azimuth((-1.0, 0.0), north) == pytest.approx(270.0)
    # true north rotated 30 degrees anticlockwise: a south-facing normal points to 210 degrees
    n30 = (-0.5, math.sqrt(3) / 2)
    assert azimuth((0.0, -1.0), n30) == pytest.approx(210.0)
    assert north_angle(n30) == pytest.approx(30.0)
