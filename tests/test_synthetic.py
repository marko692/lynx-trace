"""Every synthetic fixture meets the synthetic tolerances (spec section 12).

Tolerances: lengths and positions within 1 mm, angles within 0.01 degrees, areas within 0.01 m2.
One test per fixture and parameter group, so a failure names the fixture and the group.
"""
from __future__ import annotations

import pytest

from synthetic_cache import FIXTURES, checks_for, describe

GROUPS = ["building", "site", "storey", "slab", "facade"]  # "column" joins in M4


@pytest.mark.parametrize("group", GROUPS)
@pytest.mark.parametrize("name", FIXTURES)
def test_fixture_meets_synthetic_tolerances(name, group):
    checks, unmatched = checks_for(name, group)
    fails = [c for c in checks if not c.passed]
    assert not fails, f"{name} {group}: {len(fails)} of {len(checks)} checks fail\n{describe(fails)}"
