"""M6: the Grasshopper reader core (pure Python), the component script, and the .3dm export."""
from __future__ import annotations

import ast
import importlib.util
import json
import math

import pytest
import rhino3dm

from conftest import ROOT
from synthetic_cache import result

from lynxtrace.export3dm import write_3dm

spec = importlib.util.spec_from_file_location("lynxtrace_gh_core", ROOT / "grasshopper" / "core.py")
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)
SCRIPT = ROOT / "grasshopper" / "lynxtrace_reader.py"


def doc(name="S2"):
    return json.loads(json.dumps(result(name)[0]))


def test_core_has_no_rhino_imports():
    tree = ast.parse((ROOT / "grasshopper" / "core.py").read_text(encoding="utf-8"))
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
           {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert mods <= {"__future__", "json", "math"}, mods


def test_component_script_is_short_and_has_the_specified_inputs_and_outputs():
    text = SCRIPT.read_text(encoding="utf-8")
    assert len(text.splitlines()) < 80
    for name in ("json_text", "path", "module", "storey", "reload"):
        assert name in text
    tree = ast.parse(text)
    assigned = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets
                if isinstance(t, ast.Name)}
    assert {"outlines", "facades", "panels", "columns", "north", "info", "planes", "plane_lines",
            "plane_panels"} <= assigned


def test_load_from_text_and_from_file(tmp_path):
    d = doc()
    p = tmp_path / "r.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    assert core.load(path=str(p))["schema"] == "lynxtrace/0.2"
    assert core.load(json_text=json.dumps(d))["schema"] == "lynxtrace/0.2"
    with pytest.raises(ValueError):
        core.load(json_text='{"schema": "other"}')


def test_outlines_and_facades_for_s2():
    d = doc()
    outs = core.outlines(d)
    assert len(outs) == 4 and all(o[0] == o[-1] and len(o) == 5 for o in outs)
    assert [o[0][2] for o in outs] == [0.0, 3.3, 6.6, 9.9]
    fac = core.facades(d, 1)
    assert len(fac) == 4
    assert fac[0][:4] == [(0.0, 0.0, 0.0), (24.0, 0.0, 0.0), (24.0, 0.0, 3.3), (0.0, 0.0, 3.3)]


def test_panels_follow_the_module():
    d = doc()
    p15 = core.panels(d, 1.5, 1)
    assert len(p15) == 2 * 16 + 2 * 8  # 24 m / 1.5 = 16, 12 m / 1.5 = 8
    p5 = core.panels(d, 5.0, 1)
    # 24 m: 4 x 5 m + 4 m remainder; 12 m: 2 x 5 m + 2 m remainder
    assert len(p5) == 2 * 5 + 2 * 3
    widths = sorted({round(math.dist(r[0][:2], r[1][:2]), 6) for r in p5})
    assert widths == [2.0, 4.0, 5.0]
    with pytest.raises(ValueError):
        core.panels(d, 0)


def test_storey_selection():
    d = doc()
    # 1-based storey numbers, as `index` in the result: 0 (or None, or a negative value) shows all storeys
    assert len(core.outlines(d, 0)) == 4 and len(core.outlines(d, None)) == 4 and len(core.outlines(d, -1)) == 4
    assert len(core.outlines(d, 1)) == 1 and core.outlines(d, 1)[0][0][2] == 0.0
    assert len(core.outlines(d, 3)) == 1 and core.outlines(d, 3)[0][0][2] == 6.6
    assert core.outlines(d, 4)[0][0][2] == 9.9
    with pytest.raises(IndexError):
        core.outlines(d, 5)
    with pytest.raises(IndexError):
        core.outlines(d, 9)


def test_columns_and_inclined_column():
    assert len(core.columns(doc("S2"))) == 36
    cols = core.columns(doc("S4"), 1)
    inclined = [c for c in cols if c[0][:2] != c[1][:2]]
    assert len(inclined) == 1
    a, b = inclined[0]
    assert a == pytest.approx((24.0, 14.0, 0.0)) and b == pytest.approx((24.5, 14.0, 3.6))


def test_north_arrow():
    s, e, assumed = core.north(doc("S2_north30"), length=10.0)
    assert not assumed
    assert (e[0] - s[0], e[1] - s[1]) == pytest.approx((-5.0, 8.660254), abs=1e-6)
    assert core.north(doc("S1"))[2] is True


def test_info_lines():
    lines = core.info(doc())
    assert lines[0].startswith("file: S2.ifc (IFC4)")
    assert [line.split(":")[0] for line in lines if line.startswith("storey ")] == ["storey 1", "storey 2", "storey 3", "storey 4"]


def test_export_3dm_layers_and_objects(tmp_path):
    out = tmp_path / "s2.3dm"
    counts = write_3dm(doc(), out, module=1.5)
    assert counts == {"Outlines": 4, "Facades": 16, "Panels": 4 * 48, "Facade planes": 4, "Plane lines": 22,
                      "Plane panels": 192, "Columns": 36, "North": 1}
    m = rhino3dm.File3dm.Read(str(out))
    names = sorted(m.Layers[i].Name for i in range(len(m.Layers)))
    assert names == sorted(["Outlines", "Facades", "Panels 1.5 m", "Columns", "North", "Info", "Facade planes",
                            "Plane lines", "Plane panels 1.5 m"])
    assert len(m.Objects) == 4 + 16 + 192 + 4 + 22 + 192 + 36 + 1 + 2
    assert m.Settings.ModelUnitSystem == rhino3dm.UnitSystem.Meters


def test_plane_surfaces_lines_and_panels_s2():
    d = doc()
    surf = core.plane_surfaces(d)
    assert len(surf) == 4
    assert surf[0] == [(0.0, 0.0, 0.0), (24.0, 0.0, 0.0), (24.0, 0.0, 13.2), (0.0, 0.0, 13.2)]
    lines = core.plane_lines(d)
    assert len(lines) == 4 * 4 + 3 + 3  # storey lines on four planes, column axes on the two long planes
    assert len(core.plane_panels(d, 1.5)) == 192


def test_plane_panels_share_one_grid_across_storeys():
    d = doc("S4_setback")
    south = [r for r in core.plane_panels(d, 1.5) if abs(r[0][1]) < 1e-9 and abs(r[1][1]) < 1e-9]
    upper = sorted({(round(r[0][0], 6), round(r[1][0], 6)) for r in south if r[0][2] > 13.0})
    lower = sorted({(round(r[0][0], 6), round(r[1][0], 6)) for r in south if r[0][2] < 1.0})
    assert upper[0] == (4.0, 4.5)  # the set-back storeys start at x = 4 with a part panel
    assert set(upper[1:]) <= set(lower)  # then follow the joints of the storeys below
