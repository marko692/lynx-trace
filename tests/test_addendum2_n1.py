"""Addendum 2, N1: floor slabs and roof slabs (B1), holes too small to be openings (B3)."""
from __future__ import annotations

import numpy as np
import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import pytest
from shapely.geometry import Polygon

from synthetic_cache import result
from test_robustness import add_slab, base_file, codes, run

from lynxtrace import slabs as S
from lynxtrace.storeys import slab_class


def test_attic_outline_uses_the_floor_slab_only():
    doc, f = result("S5_roof_slabs")
    attic = doc["storeys"][1]
    assert attic["slab"]["area"]["value"] == pytest.approx(9.8 * 7.8, abs=0.01)
    assert attic["slab"]["thickness"]["value"] == pytest.approx(0.2)
    assert "roof slabs excluded" in attic["slab"]["area"]["method"]
    assert len(attic["roof_slabs"]) == 2
    assert {f.by_guid(r["global_id"]).PredefinedType for r in attic["roof_slabs"]} == {"ROOF"}
    assert doc["storeys"][0]["roof_slabs"] == []


def test_roof_slabs_still_set_the_height_and_are_the_slab_above():
    doc, f = result("S5_roof_slabs")
    assert doc["building"]["height"]["value"] == pytest.approx(6.506, abs=0.001)
    top_el = f.by_guid(doc["building"]["height"]["evidence"][0])
    assert top_el.is_a("IfcSlab") and top_el.PredefinedType == "ROOF"
    seg = doc["storeys"][1]["facade_segments"][0]["opening"]
    assert seg["clear_height"] == pytest.approx(0.645, abs=0.001)
    assert seg["confidence"] == "medium" and "holds at the sample points only" in seg["method"]
    lower = doc["storeys"][0]["facade_segments"][0]["opening"]
    assert lower["clear_height"] == pytest.approx(2.8) and "inclined" not in lower["method"]


def test_parts_of_an_ifcroof_are_roof_slabs():
    doc, f = result("S5_roof_slabs_roofparts")
    parts = [f.by_guid(r["global_id"]) for r in doc["storeys"][1]["roof_slabs"]]
    assert len(parts) == 2 and {p.PredefinedType for p in parts} == {"NOTDEFINED"}
    assert all(slab_class(p) == "roof" for p in parts)
    assert doc["storeys"][1]["slab"]["area"]["value"] == pytest.approx(76.44, abs=0.01)
    # untyped roof parts never set Z_base
    assert doc["building"]["height"]["confidence"] == "high"


def test_storey_with_only_roof_slabs(tmp_path):
    f, body, storey = base_file()
    add_slab(f, body, storey, top=0.0)
    upper = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="Roof level")
    upper.Elevation = 3.0
    ifcopenshell.api.geometry.edit_object_placement(f, product=upper)
    ifcopenshell.api.aggregate.assign_object(f, products=[upper], relating_object=f.by_type("IfcBuilding")[0])
    add_slab(f, body, upper, top=3.3, ptype="ROOF")
    doc = run(f, tmp_path)
    roof_level = doc["storeys"][1]
    assert roof_level["slab"]["area"]["reason"] == "the storey contains only roof slabs"
    assert len(roof_level["roof_slabs"]) == 1
    assert doc["building"]["storey_count"]["value"] == 1
    assert doc["building"]["height"]["value"] == pytest.approx(3.3)


@pytest.mark.parametrize("hole,kept", [
    ([(1, 1), (1.05, 1), (1.05, 1.05), (1, 1.05)], False),  # 50 x 50 mm: area 0.0025 m2
    ([(2, 2), (2.056, 2), (2.056, 2.00043), (2, 2.00043)], False),  # sliver 56 x 0.43 mm
    ([(3, 1), (3.004, 1), (3.004, 6), (3, 6)], False),  # 4 mm wide, 0.02 m2: too narrow
    ([(5, 2), (6, 2), (6, 3), (5, 3)], True),  # 1.0 x 1.0 m shaft
    ([(7, 2), (7.2, 2), (7.2, 2.1), (7, 2.1)], True),  # 0.2 x 0.1 m: 0.02 m2, 0.1 m wide
])
def test_filter_holes(hole, kept):
    poly = Polygon([(0, 0), (10, 0), (10, 8), (0, 8)], [hole])
    areas, rings, ignored = S.filter_holes(poly)
    assert (len(areas) == 1) == kept and (len(ignored) == 1) == (not kept)


def test_tiny_opening_is_filled_and_reported(tmp_path):
    f, body, storey = base_file()
    slab = add_slab(f, body, storey, top=0.0)
    for name, (x0, y0, w) in {"tiny": (2.0, 2.0, 0.05), "shaft": (5.0, 2.0, 1.0)}.items():
        op = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", name=name)
        rep = ifcopenshell.api.geometry.add_slab_representation(
            f, context=body, depth=0.6, polyline=[(x0, y0), (x0 + w, y0), (x0 + w, y0 + w), (x0, y0 + w)])
        ifcopenshell.api.geometry.assign_representation(f, product=op, representation=rep)
        m = np.eye(4)
        m[2, 3] = -0.4
        ifcopenshell.api.geometry.edit_object_placement(f, product=op, matrix=m)
        f.create_entity("IfcRelVoidsElement", GlobalId=ifcopenshell.guid.new(), RelatingBuildingElement=slab,
                        RelatedOpeningElement=op)
    doc = run(f, tmp_path)
    sl = doc["storeys"][0]["slab"]
    assert sl["holes"]["value"] == {"count": 1, "area": 1.0}
    assert sl["area"]["value"] == pytest.approx(59.0, abs=0.01)
    assert "HOLE_IGNORED" in codes(doc)
