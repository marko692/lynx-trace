"""M8 hardening: unusual but valid models produce schema-valid results with reasons, never crashes."""
from __future__ import annotations

import numpy as np
import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import pytest

from lynxtrace import evidence, extract, output


def base_file(schema="IFC4", with_spatial=True):
    f = ifcopenshell.api.project.create_file(version=schema)
    project = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="P")
    metre = ifcopenshell.api.unit.add_si_unit(f, unit_type="LENGTHUNIT")
    ifcopenshell.api.unit.assign_unit(f, units=[metre])
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    body = ifcopenshell.api.context.add_context(f, context_type="Model", context_identifier="Body",
                                                target_view="MODEL_VIEW", parent=model)
    storey = None
    if with_spatial:
        site = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="Site")
        building = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="B")
        storey = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="L1")
        storey.Elevation = 0.0
        ifcopenshell.api.aggregate.assign_object(f, products=[site], relating_object=project)
        ifcopenshell.api.aggregate.assign_object(f, products=[building], relating_object=site)
        ifcopenshell.api.aggregate.assign_object(f, products=[storey], relating_object=building)
        for e in (site, building, storey):
            ifcopenshell.api.geometry.edit_object_placement(f, product=e)
    return f, body, storey


def add_slab(f, body, storey=None, top=0.0, ptype="FLOOR"):
    slab = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSlab", predefined_type=ptype)
    rep = ifcopenshell.api.geometry.add_slab_representation(f, context=body, depth=0.2,
                                                           polyline=[(0, 0), (10, 0), (10, 6), (0, 6)])
    ifcopenshell.api.geometry.assign_representation(f, product=slab, representation=rep)
    m = np.eye(4)
    m[2, 3] = top - 0.2
    ifcopenshell.api.geometry.edit_object_placement(f, product=slab, matrix=m)
    if storey is not None:
        ifcopenshell.api.spatial.assign_container(f, products=[slab], relating_structure=storey)
    return slab


def run(f, tmp_path, name="m.ifc"):
    p = tmp_path / name
    f.write(str(p))
    doc, model = extract.extract(p, deterministic=True)
    assert output.validate(doc) == []
    assert evidence.unresolved_evidence(doc, model) == []
    return doc


def codes(doc):
    return {w["code"] for w in doc["log"]["warnings"]}


def test_project_without_anything(tmp_path):
    f, _, _ = base_file(with_spatial=False)
    doc = run(f, tmp_path)
    assert doc["storeys"] == []
    assert doc["building"]["height"]["value"] is None and doc["building"]["height"]["reason"]
    assert doc["building"]["storey_count"]["reason"] == "the file has no IfcBuildingStorey"
    assert doc["site"]["latitude"]["reason"] == "the file has no IfcSite"
    assert doc["building"]["footprint"]["length"]["value"] is None
    assert "TRUE_NORTH_ASSUMED" in codes(doc)


def test_storey_without_slabs(tmp_path):
    f, _, _ = base_file()
    doc = run(f, tmp_path)
    st = doc["storeys"][0]
    assert st["slab"]["area"]["value"] is None and st["slab"]["area"]["reason"] == "the storey contains no IfcSlab"
    assert st["facade_segments"] == []
    assert doc["building"]["storey_count"]["value"] == 0


def test_slab_outside_any_storey_is_assigned_by_z(tmp_path):
    f, body, _ = base_file()
    add_slab(f, body, storey=None, top=0.0)
    doc = run(f, tmp_path)
    assert "ELEMENT_ASSIGNED_BY_Z" in codes(doc)
    assert doc["storeys"][0]["slab"]["area"]["value"] == pytest.approx(60.0)
    assert len(doc["storeys"][0]["facade_segments"]) == 4


def test_ifc4x3_is_read_best_effort(tmp_path):
    f, body, storey = base_file("IFC4X3")
    add_slab(f, body, storey)
    doc = run(f, tmp_path)
    assert "SCHEMA_BEST_EFFORT" in codes(doc)
    assert doc["source"]["ifc_schema"].startswith("IFC4X3")
    assert doc["storeys"][0]["slab"]["gross_area"]["value"] == pytest.approx(60.0)


def test_slab_far_below_every_storey_is_left_unassigned(tmp_path):
    f, body, _ = base_file()
    add_slab(f, body, storey=None, top=-5.0, ptype="BASESLAB")
    doc = run(f, tmp_path)
    assert "ELEMENT_UNASSIGNED" in codes(doc)
    assert doc["storeys"][0]["slab"]["area"]["value"] is None
    # building-level values still use it
    assert doc["building"]["height"]["value"] == pytest.approx(0.0)


def test_column_without_body_is_reported_as_warning(tmp_path):
    f, body, storey = base_file()
    add_slab(f, body, storey)
    col = ifcopenshell.api.root.create_entity(f, ifc_class="IfcColumn")
    ifcopenshell.api.spatial.assign_container(f, products=[col], relating_structure=storey)
    doc = run(f, tmp_path)
    assert "COLUMN_NO_GEOMETRY" in codes(doc)
    assert doc["storeys"][0]["columns"] == []
