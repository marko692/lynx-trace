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


def models(root: Path) -> list[tuple[str, str, Path]]:
    out = []
    for cls in CLASSES:
        d = root / "benchmark" / cls
        if d.exists():
            out += [(cls, p.stem, p) for p in sorted(d.glob("*.ifc"))]
    return out


def run(root: Path, runs: int = 3) -> int:
    root = Path(root).resolve()
    results = root / "results"
    found = models(root)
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
    (results / "timings.json").write_text(json.dumps(timings, indent=2) + "\n", encoding="utf-8", newline="\n")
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
