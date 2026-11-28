#! python 3
"""LYNX TRACE reader: Rhino 8 Grasshopper Script component (Python 3). UNTESTED INSIDE RHINO.
Inputs (Item access): json_text (str), path (str), module (float), storey (int), reload (bool)
Outputs: outlines, facades, panels, columns, north, info, planes, plane_lines, plane_panels.
Wiring: docs/grasshopper.md.
All logic is in core.py (same folder as the saved .gh file, or the folder in LYNXTRACE_GH);
this script only turns its lists into RhinoCommon geometry.
"""
import os
import importlib.util
import System
import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc
from Grasshopper.Kernel import GH_FileWatcher, GH_FileWatcherEvents


def load_core():
    gh_file = ghenv.Component.OnPingDocument().FilePath  # noqa: F821 (ghenv is provided by Grasshopper)
    for folder in (os.path.dirname(gh_file) if gh_file else "", os.environ.get("LYNXTRACE_GH", "")):
        f = os.path.join(folder, "core.py")
        if folder and os.path.isfile(f):
            spec = importlib.util.spec_from_file_location("lynxtrace_gh_core", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)  # executed on every solution, so edits to core.py apply at once
            return mod
    raise ImportError("core.py not found: save the .gh file in the lynx-trace/grasshopper folder")


def watch(file_path):
    """Expire this component when the JSON file changes (Grasshopper GH_FileWatcher)."""
    comp = ghenv.Component  # noqa: F821
    key = "lynxtrace_watch_" + str(comp.InstanceGuid)
    old = sc.sticky.get(key)
    if old and old[0] == file_path:
        return
    if old:
        old[1].Dispose()
    expire = System.Action(lambda: comp.ExpireSolution(True))
    changed = GH_FileWatcher.FileChangedSimple(lambda name: Rhino.RhinoApp.InvokeOnUiThread(expire))
    sc.sticky[key] = (file_path, GH_FileWatcher.CreateFileWatcher(file_path, GH_FileWatcherEvents.Changed, changed))


def pt(p):
    return rg.Point3d(p[0], p[1], p[2])


def polyline(points):
    return rg.PolylineCurve([pt(p) for p in points])


core = load_core()
_ = reload  # noqa: F821  any change of this input (a Button) re-runs the component, which re-reads the file
if path and not json_text:  # noqa: F821 (inputs are injected by the component)
    watch(os.path.abspath(path))  # noqa: F821
doc = core.load(json_text=json_text, path=path)  # noqa: F821  read again on every solution
level = 0 if storey is None else int(storey)  # noqa: F821  0 = all storeys, 1 to N = that storey
width = float(module) if module else 1.5  # noqa: F821

outlines = [polyline(r) for r in core.outlines(doc, level)]
facades = [polyline(r) for r in core.facades(doc, level)]
panels = [polyline(r) for r in core.panels(doc, width, level)]
columns = [rg.Line(pt(a), pt(b)) for a, b in core.columns(doc, level)]
planes = [rg.NurbsSurface.CreateFromCorners(*[pt(c) for c in r]) for r in core.plane_surfaces(doc)]
plane_lines = [rg.Line(pt(a), pt(b)) for a, b in core.plane_lines(doc)]
plane_panels = [polyline(r) for r in core.plane_panels(doc, width)]
start, end, assumed = core.north(doc)
north = rg.Line(pt(start), pt(end))
info = core.info(doc) + [f"panel module: {width} m"] + (["TRUE NORTH ASSUMED (not in file)"] if assumed else [])
