"""Bad input gives the right exit code and no traceback (spec sections 5 and 12)."""
from __future__ import annotations

import subprocess
import sys

import pytest

from conftest import ROOT

SYN = ROOT / "benchmark" / "synthetic"


def run(*args, cwd=ROOT):
    p = subprocess.run([sys.executable, "-m", "lynxtrace.cli", *map(str, args)], capture_output=True, text=True,
                       cwd=cwd)
    return p.returncode, p.stdout, p.stderr


def no_traceback(err):
    return "Traceback" not in err


@pytest.fixture()
def bad_files(tmp_path):
    empty = tmp_path / "empty.ifc"
    empty.write_bytes(b"")
    text = tmp_path / "notes.ifc"
    text.write_text("This is a text file, not an IFC model.\n", encoding="utf-8")
    full = (SYN / "S2.ifc").read_bytes()
    trunc = tmp_path / "truncated.ifc"
    trunc.write_bytes(full[: len(full) // 3])
    head_only = tmp_path / "header_only.ifc"
    head_only.write_bytes(full[: full.index(b"DATA;")])
    other = tmp_path / "ifc2x2.ifc"
    other.write_bytes(full.replace(b"FILE_SCHEMA(('IFC4'));", b"FILE_SCHEMA(('IFC2X2_FINAL'));"))
    binary = tmp_path / "image.ifc"
    binary.write_bytes(bytes(range(256)) * 10)
    return {"empty": empty, "text": text, "truncated": trunc, "header_only": head_only, "other": other,
            "binary": binary, "missing": tmp_path / "missing.ifc"}


@pytest.mark.parametrize("kind,code", [("empty", 2), ("text", 2), ("truncated", 2), ("header_only", 2),
                                       ("binary", 2), ("missing", 2), ("other", 3)])
def test_bad_input_exit_code_and_no_traceback(bad_files, tmp_path, kind, code):
    rc, out, err = run("extract", bad_files[kind], "--out", tmp_path / "out.json")
    assert rc == code, (rc, err)
    assert no_traceback(err) and no_traceback(out)
    assert "lynxtrace:" in err
    assert not (tmp_path / "out.json").exists()


@pytest.mark.parametrize("args", [(), ("extract",), ("extract", "x.ifc"), ("frobnicate",), ("benchmark",)])
def test_usage_errors_exit_1(args):
    rc, out, err = run(*args)
    assert rc == 1, (rc, err)
    assert no_traceback(err)


def test_validate_command(tmp_path):
    out = tmp_path / "s1.json"
    rc, _, err = run("extract", SYN / "S1.ifc", "--out", out, "--deterministic")
    assert rc == 0, err
    rc, stdout, _ = run("validate", out)
    assert rc == 0 and "valid" in stdout
    out.write_text('{"schema": "lynxtrace/0.1"}', encoding="utf-8")
    rc, stdout, err = run("validate", out)
    assert rc == 2 and "invalid" in stdout and no_traceback(err)
    out.write_text("not json", encoding="utf-8")
    rc, _, err = run("validate", out)
    assert rc == 2 and no_traceback(err)
