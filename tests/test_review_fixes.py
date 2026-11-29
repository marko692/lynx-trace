"""Regression tests for code-review fixes (class tolerances, completeness, CLI, Grasshopper reader)."""
import importlib.util
import math
from pathlib import Path

from lynxtrace import __version__, cli, evaluate

ROOT = Path(__file__).resolve().parent.parent


def _doc(height=10.0, north=20.0, area=100.0):
    rad = math.radians(north)
    return {
        "model": {"id": "M1"},
        "project": {"true_north": {"value": [-math.sin(rad), math.cos(rad)]}},
        "building": {
            "height": {"value": height},
            "storey_count": {"value": 3},
        },
        "storeys": [
            {
                "index": 1,
                "name": "Level 1",
                "elevation": {"value": 0.0},
                "floor_to_floor": {"value": 3.0},
                "clear_height": {"value": 2.75},
                "slab": {
                    "area": {"value": area},
                    "gross_area": {"value": area},
                    "length": {"value": 10.0},
                    "width": {"value": 10.0},
                    "thickness": {"value": 0.25},
                },
                "facade_segments": [],
                "columns": [],
            }
        ],
        "facade_planes": [],
        "log": {"warnings": [], "errors": []},
    }


def _rows(height=10.005, north=20.2, area=100.05):
    return [
        {"parameter": "building.height", "storey": "", "value": str(height), "unit": "m"},
        {"parameter": "project.true_north.angle", "storey": "", "value": str(north), "unit": "deg"},
        {"parameter": "slab.area", "storey": "1", "value": str(area), "unit": "m2"},
    ]


def test_class_specific_evaluation_tolerances():
    doc = _doc()
    rows = _rows(height=10.005, north=20.2, area=100.05)  # 5 mm, 0.2 deg, 0.05 m2
    synth_checks, _ = evaluate.compare(doc, rows, tolerance_scale=evaluate.profile_for_class("synthetic"))
    human_checks, _ = evaluate.compare(doc, rows, tolerance_scale=evaluate.profile_for_class("authored"))
    public_checks, _ = evaluate.compare(doc, rows, tolerance_scale=evaluate.profile_for_class("public"))

    assert len(synth_checks) == 3 and all(not c.passed for c in synth_checks)
    assert len(human_checks) == 3 and all(c.passed for c in human_checks)
    assert len(public_checks) == 3 and all(c.passed for c in public_checks)

    # Exceeding human tolerance (12 mm, 0.6 deg, 0.15 m2) must fail authored too.
    bad_rows = _rows(height=10.012, north=20.6, area=100.15)
    bad_human, _ = evaluate.compare(doc, bad_rows, tolerance_scale=evaluate.profile_for_class("authored"))
    assert len(bad_human) == 3 and all(not c.passed for c in bad_human)


def test_ground_truth_completeness_excludes_all_extra_results():
    checks = [
        evaluate.Check("building.height", "", "", 10.0, 10.0, 0.0, "mm", True),
        evaluate.Check("facade.plane", "", "p1", None, 12.0, None, "", False, "extra", extra_result=True),
        evaluate.Check("facade.existing_opening", "1", "o1", None, 1.5, None, "", False, "extra", extra_result=True),
        evaluate.Check("facade.segment", "1", "s1", None, 8.0, None, "", False, "extra", extra_result=True),
        evaluate.Check("column", "1", "c1", None, 1, None, "", False, "extra", extra_result=True),
    ]
    assert evaluate.ground_truth_completeness(checks) == (1.0, 1, 1)


def test_cli_version_and_invalid_runs(capsys):
    rc = cli.main(["--version"])
    out = capsys.readouterr().out
    assert rc == 0
    assert __version__ in out

    rc_bad = cli.main(["benchmark", "run", "--runs", "0"])
    assert rc_bad == cli.EXIT_USAGE


def test_grasshopper_core_clean_path(tmp_path):
    spec = importlib.util.spec_from_file_location("gh_core_test", ROOT / "grasshopper" / "core.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sample = tmp_path / "S2.json"
    sample.write_text('{"schema": "lynxtrace/0.2"}', encoding="utf-8")
    assert mod.clean_path(f'  "{sample}"\r\n') == str(sample)
    assert mod.clean_path(" 'S2.json' ") == "S2.json"
    assert mod.clean_path("   ") == ""
