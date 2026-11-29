#! python 3
"""LYNX TRACE reader: Rhino 8 Grasshopper Script component (Python 3). UNTESTED INSIDE RHINO.
Inputs (Item access): json_text (str), path (str), module (float), storey (int), reload (bool)
Outputs: outlines, facades, panels, columns, north, info, planes, plane_lines, plane_panels.
Wiring: docs/grasshopper.md. Pure-Python logic lives in core.py.
"""
import importlib.util, os, System, Rhino, Rhino.Geometry as rg, scriptcontext as sc
from Grasshopper.Kernel import GH_RuntimeMessageLevel as MsgLevel
try:
    from Grasshopper.Kernel import GH_FileWatcher, GH_FileWatcherEvents
except Exception:
    GH_FileWatcher = GH_FileWatcherEvents = None

def _dirs():
    d = ghenv.Component.OnPingDocument()  # noqa: F821
    return (os.path.dirname(d.FilePath) if d and d.FilePath else "", os.environ.get("LYNXTRACE_GH", "").strip())

def load_core():
    for folder in _dirs():
        f = os.path.join(folder, "core.py") if folder else ""
        if f and os.path.isfile(f):
            spec = importlib.util.spec_from_file_location("lynxtrace_gh_core", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise ImportError("core.py not found: extract the zip and save lynxtrace.gh next to core.py (or set LYNXTRACE_GH)")

def watch(file_path):
    comp, key = ghenv.Component, "lynxtrace_watch_" + str(ghenv.Component.InstanceGuid)  # noqa: F821
    old = sc.sticky.get(key)
    if not file_path or not os.path.isfile(file_path):
        if old: sc.sticky.pop(key, None)[1].Dispose()
        return None
    if GH_FileWatcher is None: return "Automatic file watching unavailable; use the reload button."
    if old and old[0] == file_path: return None
    if old: sc.sticky.pop(key, None)[1].Dispose()
    try:
        exp = System.Action(lambda: comp.OnPingDocument() and comp.ExpireSolution(True))
        cb = GH_FileWatcher.FileChangedSimple(lambda _n: Rhino.RhinoApp.InvokeOnUiThread(exp))
        sc.sticky[key] = (file_path, GH_FileWatcher.CreateFileWatcher(file_path, GH_FileWatcherEvents.Changed, cb))
        return None
    except Exception as exc:
        return f"File watcher disabled ({exc}); use the reload button."

def pt(p): return rg.Point3d(float(p[0]), float(p[1]), float(p[2]))

def polyline(points):
    pl = rg.Polyline()
    for p in points: pl.Add(float(p[0]), float(p[1]), float(p[2]))
    return pl.ToPolylineCurve()

outlines = []; facades = []; panels = []; columns = []; planes = []; plane_lines = []; plane_panels = []; info = []; north = None
_ = reload  # noqa: F821
core = load_core()
raw = core.clean_path(path)  # noqa: F821
resolved = (os.path.normpath(raw) if os.path.isabs(raw) else next((c for b in _dirs() if b and os.path.isfile(c := os.path.normpath(os.path.join(b, raw)))), os.path.abspath(raw))) if raw else ""
text_in = json_text.strip() if isinstance(json_text, str) and json_text.strip() else None  # noqa: F821
if not text_in and not resolved:
    watch(None)
    info = ["Connect a LYNX TRACE result file to 'path' (e.g. S2.json) or pass JSON text to 'json_text'."]
    ghenv.Component.AddRuntimeMessage(MsgLevel.Warning, info[0])  # noqa: F821
else:
    doc = core.load(json_text=text_in, path=resolved or None)
    w_warn = watch(resolved if (resolved and not text_in) else None)
    level = 0 if storey is None else int(storey); width = 1.5 if module is None else float(module)  # noqa: F821
    outlines = [polyline(r) for r in core.outlines(doc, level)]; facades = [polyline(r) for r in core.facades(doc, level)]
    panels = [polyline(r) for r in core.panels(doc, width, level)]; columns = [rg.Line(pt(a), pt(b)) for a, b in core.columns(doc, level)]
    planes = [s for r in core.plane_surfaces(doc) if len(r) == 4 for s in (rg.NurbsSurface.CreateFromCorners(*(pt(c) for c in r)),) if s]
    plane_lines = [rg.Line(pt(a), pt(b)) for a, b in core.plane_lines(doc)]; plane_panels = [polyline(r) for r in core.plane_panels(doc, width)]
    start, end, assumed = core.north(doc)
    north = rg.Line(pt(start), pt(end))
    active = getattr(Rhino.RhinoDoc, "ActiveDoc", None)
    u_warn = f"Rhino units are {active.ModelUnitSystem}; use Meters." if active and active.ModelUnitSystem != Rhino.UnitSystem.Meters else None
    for w in (u_warn, w_warn):
        if w: ghenv.Component.AddRuntimeMessage(MsgLevel.Warning, w)  # noqa: F821
    info = core.info(doc) + [f"panel module: {width} m"] + (["TRUE NORTH ASSUMED (not in file)"] if assumed else []) + [f"WARNING: {w}" for w in (u_warn, w_warn) if w]
