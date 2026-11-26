"""Write the reader geometry to a Rhino .3dm file with rhino3dm, on named layers (spec section 11).

The geometry is exactly what grasshopper/core.py produces for the Grasshopper component, so a
person can check results in Rhino without Grasshopper.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import rhino3dm

CORE_PATH = Path(__file__).resolve().parents[2] / "grasshopper" / "core.py"
LAYERS = [("Outlines", (0, 0, 0, 255)), ("Facades", (40, 110, 200, 255)), ("Panels", (120, 170, 230, 255)),
          ("Columns", (200, 60, 40, 255)), ("North", (0, 150, 60, 255)), ("Info", (90, 90, 90, 255)),
          ("Facade planes", (70, 70, 160, 255)), ("Plane lines", (110, 110, 110, 255)),
          ("Plane panels", (150, 190, 120, 255))]


def load_core():
    spec = importlib.util.spec_from_file_location("lynxtrace_gh_core", CORE_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _polyline(model, points, layer):
    pl = rhino3dm.Point3dList()
    for x, y, z in points:
        pl.Add(float(x), float(y), float(z))
    attrs = rhino3dm.ObjectAttributes()
    attrs.LayerIndex = layer
    return model.Objects.AddPolyline(pl, attrs)


def write_3dm(doc: dict, path, module: float = 1.5) -> dict:
    core = load_core()
    model = rhino3dm.File3dm()
    model.Settings.ModelUnitSystem = rhino3dm.UnitSystem.Meters
    idx = {}
    for name, colour in LAYERS:
        layer = rhino3dm.Layer()
        layer.Name = f"{name} {module:g} m" if name in ("Panels", "Plane panels") else name
        layer.Color = colour
        idx[name] = model.Layers.Add(layer)
    counts = {}
    for name, items in (("Outlines", core.outlines(doc)), ("Facades", core.facades(doc)),
                        ("Panels", core.panels(doc, module))):
        for pts in items:
            _polyline(model, pts, idx[name])
        counts[name] = len(items)
    for name, items in (("Facade planes", [r + [r[0]] for r in core.plane_surfaces(doc)]),
                        ("Plane lines", [list(l) for l in core.plane_lines(doc)]),
                        ("Plane panels", core.plane_panels(doc, module))):
        for pts in items:
            _polyline(model, pts, idx[name])
        counts[name] = len(items)
    cols = core.columns(doc)
    for a, b in cols:
        _polyline(model, [a, b], idx["Columns"])
    counts["Columns"] = len(cols)
    start, end, assumed = core.north(doc)
    _polyline(model, [start, end], idx["North"])
    attrs = rhino3dm.ObjectAttributes()
    attrs.LayerIndex = idx["North"]
    model.Objects.AddTextDot("N (assumed)" if assumed else "N", rhino3dm.Point3d(*end), attrs)
    counts["North"] = 1
    attrs = rhino3dm.ObjectAttributes()
    attrs.LayerIndex = idx["Info"]
    model.Objects.AddTextDot(doc["source"]["file"], rhino3dm.Point3d(*start), attrs)
    if not model.Write(str(path), 8):
        raise OSError(f"rhino3dm could not write {path}")
    return counts
