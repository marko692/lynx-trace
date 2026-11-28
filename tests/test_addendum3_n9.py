"""Addendum 3, N9: vertices rounded to 0.1 micrometre (C4, Q90) and the perturbation check."""
from __future__ import annotations

import sys

import numpy as np

from conftest import ROOT
from synthetic_cache import SYN

from lynxtrace import geometry as G
from lynxtrace import tolerances as T
from lynxtrace.tolerant import compare_tolerant

sys.path.insert(0, str(ROOT / "tools"))
import perturb_check  # noqa: E402


def test_vertices_are_rounded_to_a_tenth_of_a_micrometre():
    raw = np.array([[7.03525 + 3e-15, 7.03525 - 3e-15, 1.23456789]])
    out = G.canonical_vertices(raw)
    assert T.VERTEX_DECIMALS == 7
    assert out[0, 0] == out[0, 1] == 7.03525 and out[0, 2] == 1.2345679


def test_a_last_bit_change_in_the_engine_output_changes_nothing():
    base = perturb_check.run(SYN / "S4.ifc")
    for seed in (1, 2):
        assert compare_tolerant(base, perturb_check.run(SYN / "S4.ifc", 1e-12, seed)) == []
