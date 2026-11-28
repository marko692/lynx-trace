"""`lynxtrace benchmark run`: extract every benchmark model, time it, then evaluate (spec sections 5 and 10).

Processing time: wall-clock seconds from the start of the `lynxtrace extract` process to the
JSON file being written (the process has exited), median of `runs` runs (default 3).
"""
from __future__ import annotations

import json
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

from . import __version__
from .evaluate import CLASSES


def _cpu_name() -> str:
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        if sys.platform.startswith("linux"):
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
        if sys.platform == "darwin":
            return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                                  text=True).stdout.strip()
    except Exception:
        pass
    return platform.processor() or "unknown"


def _memory_gb() -> str:
    try:
        if sys.platform == "win32":
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MEMORYSTATUSEX()
            st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
            return f"{st.ullTotalPhys / 1024 ** 3:.1f} GB"
        if sys.platform.startswith("linux"):
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemTotal"):
                    return f"{int(line.split()[1]) / 1024 ** 2:.1f} GB"
        if sys.platform == "darwin":
            b = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout)
            return f"{b / 1024 ** 3:.1f} GB"
    except Exception:
        pass
    return "unknown"


def platform_info() -> dict:
    import ifcopenshell
    return {"platform": platform.platform(), "cpu": _cpu_name(), "logical_cpus": os.cpu_count(),
            "memory": _memory_gb(), "python": platform.python_version(), "lynxtrace": __version__,
            "ifcopenshell": ifcopenshell.version}


HELDOUT = "public_heldout"
FROZEN_TAG = "definitions-frozen"


def models(root: Path, include_heldout: bool = False) -> list[tuple[str, str, Path]]:
    """Every benchmark model; held-out models only with include_heldout (addendum 2, B7)."""
    out = []
    for cls in CLASSES:
        if cls == HELDOUT and not include_heldout:
            continue
        d = root / "benchmark" / cls
        if d.exists():
            out += [(cls, p.stem, p) for p in sorted(d.glob("*.ifc"))]
    return out


def _git(root: Path, *args):
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def final_guard(root: Path) -> tuple[bool, str, dict]:
    """--final runs only on a clean working tree that carries the tag definitions-frozen (B7, Q68)."""
    rc, out = _git(root, "rev-parse", "--is-inside-work-tree")
    if rc != 0:
        return False, f"{root} is not a git working tree", {}
    rc, out = _git(root, "status", "--porcelain")
    if rc != 0 or out:
        return False, "the working tree is dirty (git status --porcelain is not empty); commit or remove the changes", {}
    rc, tag_commit = _git(root, "rev-parse", "-q", "--verify", f"refs/tags/{FROZEN_TAG}^{{commit}}")
    if rc != 0 or not tag_commit:
        return False, f"the git tag {FROZEN_TAG} is missing; a human sets it after reviewing the definitions (N1 to N7)", {}
    _, head = _git(root, "rev-parse", "HEAD")
    return True, "", {"commit": head, "tag_commit": tag_commit}


def _log_heldout(root: Path, info: dict, found: list) -> None:
    import datetime as _dt
    import hashlib
    log = root / "results" / "HELDOUT_LOG.md"
    text = log.read_text(encoding="utf-8") if log.exists() else (
        "# Held-out runs\n\nEvery `lynxtrace benchmark run --final` is logged here. Each held-out model gets one first "
        "run; later runs are repeats (addendum 2, B7).\n\n| Date (UTC) | Commit | Tag commit | Model | SHA-256 | Run |\n"
        "|---|---|---|---|---|---|\n")
    date = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
    rows = []
    for cls, mid, path in found:
        if cls != HELDOUT:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        kind = "repeat" if digest in text else "first"
        rows.append(f"| {date} | {info['commit']} | {info['tag_commit']} | {mid} | {digest} | {kind} |")
    if rows:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(text + "\n".join(rows) + "\n", encoding="utf-8", newline="\n")


def run(root: Path, runs: int = 3, final: bool = False) -> int:
    root = Path(root).resolve()
    results = root / "results"
    info = {}
    if final:
        ok, why, info = final_guard(root)
        if not ok:
            print(f"refusing --final: {why}", file=sys.stderr)
            return 1
    found = models(root, include_heldout=final)
    if not found:
        print(f"no IFC models under {root / 'benchmark'}", file=sys.stderr)
        return 1
    timings = {"platform": platform_info(), "runs": runs, "models": {}}
    failures = {}
    for cls, mid, path in found:
        out = results / cls / f"{mid}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        times, rc, err = [], 0, ""
        for _ in range(max(1, runs)):
            t0 = time.perf_counter()
            p = subprocess.run([sys.executable, "-m", "lynxtrace.cli", "extract", str(path), "--out", str(out),
                                "--deterministic"], capture_output=True, text=True, cwd=root)
            dt = time.perf_counter() - t0
            rc, err = p.returncode, p.stderr.strip()
            if rc != 0:
                break
            times.append(dt)
        if rc != 0:
            failures[mid] = {"class": cls, "code": rc, "message": err.splitlines()[-1] if err else "no message"}
            if out.exists():
                out.unlink()
            print(f"{cls}/{mid}: FAILED (exit {rc})")
            continue
        timings["models"][mid] = {"class": cls, "runs": [round(t, 3) for t in times],
                                  "median": round(statistics.median(times), 3)}
        from .report import write_report  # the plan report is written after timing, from the JSON
        write_report(json.loads(out.read_text(encoding="utf-8")), out.with_suffix(".html"))
        print(f"{cls}/{mid}: {statistics.median(times):.2f} s")
    old_t = results / "timings.json"
    if not final and old_t.exists():  # keep the timings of held-out models from an earlier --final run
        try:
            for k, v in json.loads(old_t.read_text(encoding="utf-8")).get("models", {}).items():
                if v.get("class") == HELDOUT:
                    timings["models"].setdefault(k, v)
        except ValueError:
            pass
    (results / "timings.json").write_text(json.dumps(timings, indent=2) + "\n", encoding="utf-8", newline="\n")
    if final:
        _log_heldout(root, info, found)
    fp = results / "extract_failures.json"
    if failures:
        fp.write_text(json.dumps(failures, indent=2) + "\n", encoding="utf-8", newline="\n")
    elif fp.exists():
        fp.unlink()

    # authored pairs: the same building exported from two tools (A02_<tool>.ifc)
    groups = {}
    for cls, mid, _ in found:
        if cls == "authored" and mid not in failures:
            groups.setdefault(mid.split("_")[0], []).append(mid)
    from .compare import compare_documents, to_markdown
    cdir = results / "compare"
    for key, ids in sorted(groups.items()):
        if len(ids) < 2:
            continue
        cdir.mkdir(parents=True, exist_ok=True)
        a, b = ids[0], ids[1]
        da = json.loads((results / "authored" / f"{a}.json").read_text(encoding="utf-8"))
        db = json.loads((results / "authored" / f"{b}.json").read_text(encoding="utf-8"))
        (cdir / f"{key}.md").write_text(to_markdown(compare_documents(da, db), a, b), encoding="utf-8", newline="\n")

    from .report_results import write_results
    summary = write_results(results, root / "benchmark" / "ground_truth", results / "RESULTS.md",
                            results / "timings.json")
    for doc_name in ("README.md", "REPORT.md"):
        update_results_block(root / doc_name, results / "RESULTS.md")
    print(f"wrote {results / 'RESULTS.md'}: {summary['failing_checks']} failing checks, "
          f"{summary['variants_pass']} of {summary['variants']} synthetic variants pass")
    return 0


BEGIN = "<!-- RESULTS:BEGIN (written by `lynxtrace benchmark run`; do not edit by hand) -->"
END = "<!-- RESULTS:END -->"


def update_results_block(doc_path: Path, results_md: Path) -> bool:
    """Copy the KPI overview and the variant summary of RESULTS.md into README.md or REPORT.md,
    between the RESULTS markers, so that those documents show exactly what the evaluation generated."""
    if not doc_path.exists() or not results_md.exists():
        return False
    text = doc_path.read_text(encoding="utf-8")
    if BEGIN not in text or END not in text:
        return False
    res = results_md.read_text(encoding="utf-8").splitlines()
    keep, take = [], False
    for line in res:
        if line.startswith("## "):
            take = line.startswith("## KPI overview")
        if take:
            keep.append("#" + line if line.startswith("## ") else line)
    if len(res) > 2:
        keep = [res[2], ""] + keep  # the sentence about synthetic results
    block = "\n".join([BEGIN, ""] + keep + ["", "Full tables: [results/RESULTS.md](results/RESULTS.md). Failures: "
                                            "[results/FAILURES.md](results/FAILURES.md).", "", END])
    head, rest = text.split(BEGIN, 1)
    tail = rest.split(END, 1)[1]
    doc_path.write_text(head + block + tail, encoding="utf-8", newline="\n")
    return True


PACK_CLASSES = ("authored", "public", "public_heldout")
PACK_DOCS = ("ground-truth-protocol.md", "authoring-brief.md", "definitions.md")
PACK_FORBIDDEN_SUFFIXES = (".html", ".3dm", ".py", ".pyc")


def pack(root: Path, out: Path) -> int:
    """`lynxtrace benchmark pack --out DIR` (addendum 2, B6): the folder the measuring architects receive.

    It holds the IFC files to be measured, the empty ground-truth templates with their metadata files,
    the protocol, the authoring brief, the definitions and a list of SHA-256 hashes. It holds no
    result, report, .3dm file or extractor code."""
    import hashlib
    import shutil

    root, out = Path(root).resolve(), Path(out).resolve()
    if out.exists() and any(out.iterdir()):
        print(f"{out} exists and is not empty; choose a new folder", file=sys.stderr)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    copied = []
    for cls in PACK_CLASSES:
        for ifc in sorted((root / "benchmark" / cls).glob("*.ifc")) if (root / "benchmark" / cls).exists() else []:
            dest = out / "models" / cls / ifc.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ifc, dest)
            copied.append(dest)
        gt = root / "benchmark" / "ground_truth" / cls
        for csv_path in sorted(gt.glob("*.csv")) if gt.exists() else []:
            if csv_path.name.endswith(".second.csv"):
                continue
            meta_path = csv_path.with_suffix(".meta.json")
            meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
            if meta.get("measured_by"):
                continue  # already measured: not an empty template
            for src in (csv_path, meta_path):
                if src.exists():
                    dest = out / "ground_truth" / cls / src.name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dest)
                    copied.append(dest)
    for name in PACK_DOCS:
        dest = out / "docs" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / "docs" / name, dest)
        copied.append(dest)
    readme = out / "README.txt"
    readme.write_text(
        "LYNX TRACE ground-truth pack\n\n"
        "This folder holds the IFC models to be measured, the empty ground-truth templates, the protocol, the\n"
        "authoring brief and the definitions. It holds no LYNX TRACE result, report, .3dm file or code.\n"
        "Read docs/ground-truth-protocol.md first. Declare the scope in each metadata file before measuring.\n"
        "Do not look at any LYNX TRACE output until you have handed in your measurements.\n"
        "SHA256SUMS.txt lists the SHA-256 hash of every file in this folder.\n", encoding="utf-8", newline="\n")
    copied.append(readme)
    bad = [p for p in out.rglob("*") if p.is_file() and (p.suffix in PACK_FORBIDDEN_SUFFIXES or
           (p.suffix == ".json" and not p.name.endswith(".meta.json")))]
    if bad:
        print(f"refusing: the pack would contain extractor output or code: {bad}", file=sys.stderr)
        shutil.rmtree(out)
        return 1
    lines = []
    for p in sorted(out.rglob("*")):
        if p.is_file():
            lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out).as_posix()}")
    (out / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    n_ifc = sum(1 for p in copied if p.suffix == ".ifc")
    n_tpl = sum(1 for p in copied if p.suffix == ".csv")
    print(f"wrote {out}: {n_ifc} IFC file(s), {n_tpl} empty template(s), {len(PACK_DOCS)} documents")
    return 0
