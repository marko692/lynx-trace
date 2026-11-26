"""M2: units, storeys, building height, orientation and geolocation, beyond the ground-truth values."""
from __future__ import annotations

import ifcopenshell
import pytest

from synthetic_cache import SYN, result

from lynxtrace import geometry, units


def test_geometry_engine_returns_metres_for_a_millimetre_project():
    f = ifcopenshell.open(str(SYN / "S2_mm.ifc"))
    assert units.length_scale(f) == pytest.approx(0.001)
    slab = [s for s in f.by_type("IfcSlab") if s.PredefinedType == "BASESLAB"][0]
    m = geometry.load_meshes(f, [slab])[slab.GlobalId]
    # the file stores 250.0 (millimetres); the engine returns 0.25 (metres)
    assert m.zmax - m.zmin == pytest.approx(0.25, abs=1e-9)
    assert m.verts[:, 0].max() == pytest.approx(24.0, abs=1e-9)


def test_storey_elevation_from_placement_has_medium_confidence():
    doc, _ = result("S2_noelev")
    for st in doc["storeys"]:
        assert st["elevation"]["confidence"] == "medium"
        assert "placement" in st["elevation"]["method"]
    assert any(w["code"] == "STOREY_ELEVATION_FROM_PLACEMENT" for w in doc["log"]["warnings"])


def test_true_north_default_is_flagged():
    doc, _ = result("S1")
    tn = doc["project"]["true_north"]
    assert tn["value"] == [0.0, 1.0] and tn["assumed"] is True and tn["confidence"] == "low"
    assert all(s["confidence"] == "low" for s in doc["storeys"][0]["facade_segments"])


def test_true_north_is_read_from_the_main_context():
    doc, _ = result("S2_north30")
    tn = doc["project"]["true_north"]
    assert tn["value"] == pytest.approx([-0.5, 0.8660254], abs=1e-7)
    assert tn["assumed"] is False and tn["path"].startswith("IfcProject.RepresentationContexts")


def test_missing_geolocation_is_null_with_reason():
    doc, _ = result("S2_nogeo")
    for k in ("latitude", "longitude"):
        assert doc["site"][k]["value"] is None
        assert "RefLatitude" in doc["site"][k]["reason"] or "RefLongitude" in doc["site"][k]["reason"]
    assert doc["site"]["elevation"]["value"] == 295.0


def test_map_conversion_in_both_schemas():
    for name, source in (("S2", "IfcMapConversion"), ("S2_ifc2x3", "ePSet_MapConversion")):
        mc = result(name)[0]["site"]["map_conversion"]["value"]
        assert mc["eastings"] == 462000.0 and mc["northings"] == 101000.0 and mc["crs"] == "EPSG:3794"
        assert source in mc["source"]


def test_height_base_from_untyped_slab_is_medium():
    doc, _ = result("S2_untyped")
    h = doc["building"]["height"]
    assert h["value"] == pytest.approx(13.2, abs=0.001) and h["confidence"] == "medium"


def test_height_evidence_names_top_and_base_elements():
    doc, f = result("S2")
    ev = doc["building"]["height"]["evidence"]
    classes = {f.by_guid(g).is_a() for g in ev}
    assert classes == {"IfcRoof", "IfcSlab"}


def test_application_comes_from_header_and_ifcapplication():
    doc, _ = result("S2")
    app = doc["source"]["application"]
    assert "header: LYNX TRACE fixture generator 0.1" in app
    assert "IfcApplication: LYNX TRACE fixture generator 0.1" in app
