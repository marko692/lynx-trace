"""Command line (spec section 5).

    lynxtrace extract MODEL.ifc --out result.json [--deterministic] [--3dm out.3dm] [--report out.html]
    lynxtrace validate result.json
    lynxtrace compare a.json b.json
    lynxtrace evaluate --results results/ --ground-truth benchmark/ground_truth/ --out results/RESULTS.md
    lynxtrace benchmark run
    lynxtrace benchmark pack --out DIR

Exit codes: 0 success, 1 usage error, 2 unreadable or not an IFC file, 3 unsupported schema,
4 `compare --tolerance` found differences.
Bad input never produces a traceback.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from . import __version__
from .io import EXIT_OK, EXIT_UNREADABLE, EXIT_USAGE, LynxError

EXIT_DIFFERENT = 4  # compare --tolerance found differences

log = logging.getLogger("lynxtrace")


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        sys.stderr.write(f"lynxtrace: usage error: {message}\n")
        raise SystemExit(EXIT_USAGE)


def build_parser():
    p = _Parser(prog="lynxtrace", description=f"LYNX TRACE v{__version__}: building parameters from IFC geometry.")
    p.add_argument("--version", action="version", version=f"lynxtrace {__version__}")
    sub = p.add_subparsers(dest="command", required=True, parser_class=_Parser)

    e = sub.add_parser("extract", help="extract parameters from one IFC file")
    e.add_argument("model", type=Path)
    e.add_argument("--out", type=Path, required=True)
    e.add_argument("--deterministic", action="store_true", help="leave out timestamps and timings")
    e.add_argument("--3dm", dest="rhino", type=Path, help="also write the geometry to a Rhino .3dm file")
    e.add_argument("--report", type=Path, help="also write a static HTML plan report")

    v = sub.add_parser("validate", help="validate a result document against the JSON Schema")
    v.add_argument("result", type=Path)

    c = sub.add_parser("compare", help="differences between two results for the same building")
    c.add_argument("a", type=Path)
    c.add_argument("b", type=Path)
    c.add_argument("--out", type=Path, help="write the comparison as Markdown")
    c.add_argument("--tolerance", action="store_true", help="report only differences above 1 mm, 0.01 degrees or "
                   "0.01 m2, and every difference in a count, label or null; list order is ignored; exit code 4 "
                   "when any difference is found")

    ev = sub.add_parser("evaluate", help="compare results with ground truth and write RESULTS.md")
    ev.add_argument("--results", type=Path, required=True)
    ev.add_argument("--ground-truth", type=Path, required=True)
    ev.add_argument("--out", type=Path, required=True)
    ev.add_argument("--timings", type=Path, help="JSON file with processing times (written by benchmark run)")

    b = sub.add_parser("benchmark", help="extract every benchmark model, then evaluate")
    bsub = b.add_subparsers(dest="action", required=True, parser_class=_Parser)
    br = bsub.add_parser("run")
    br.add_argument("--root", type=Path, default=Path.cwd(), help="repository root (default: current folder)")
    br.add_argument("--runs", type=int, default=3, help="timed runs per model for the processing-time median")
    br.add_argument("--final", action="store_true", help="include the held-out models; refuses without the git tag "
                    "definitions-frozen or on a dirty working tree; logs to results/HELDOUT_LOG.md")
    bp = bsub.add_parser("pack", help="write the folder the measuring architects receive (no extractor output)")
    bp.add_argument("--out", type=Path, required=True)
    bp.add_argument("--root", type=Path, default=Path.cwd(), help="repository root (default: current folder)")
    return p


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise LynxError(EXIT_UNREADABLE, f"{path} does not exist") from None
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LynxError(EXIT_UNREADABLE, f"{path} is not valid JSON: {exc}") from None


def cmd_extract(a) -> int:
    from . import extract, output
    doc, f = extract.extract(a.model, deterministic=a.deterministic)
    errors = output.validate(doc)
    if errors:
        for err in errors[:20]:
            log.error("schema: %s", err)
        raise LynxError(EXIT_UNREADABLE, f"internal error: the result for {a.model} does not validate "
                                         f"against the schema ({len(errors)} errors)")
    output.write(doc, a.out)
    if a.rhino:
        from .export3dm import write_3dm
        write_3dm(doc, a.rhino)
    if a.report:
        from .report import write_report
        write_report(doc, a.report)
    n_warn = len(doc["log"]["warnings"])
    print(f"wrote {a.out} ({len(doc['storeys'])} storeys, {n_warn} warnings)")
    if a.rhino:
        print(f"wrote {a.rhino}")
    if a.report:
        print(f"wrote {a.report}")
    return EXIT_OK


def cmd_validate(a) -> int:
    from . import output
    doc = _read_json(a.result)
    errors = output.validate(doc)
    if errors:
        for err in errors:
            print(f"invalid: {err}")
        return EXIT_UNREADABLE
    print(f"{a.result}: valid {doc.get('schema')} document")
    return EXIT_OK


def cmd_compare(a) -> int:
    da, db = _read_json(a.a), _read_json(a.b)
    if a.tolerance:
        from .tolerant import compare_tolerant, to_markdown as tol_md
        items = compare_tolerant(da, db)
        md = tol_md(items, a.a.name, a.b.name)
        if a.out:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(md, encoding="utf-8", newline="\n")
        print(md)
        return EXIT_OK if not items else EXIT_DIFFERENT
    from .compare import compare_documents, to_markdown
    rows = compare_documents(da, db)
    md = to_markdown(rows, a.a.name, a.b.name)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(md, encoding="utf-8", newline="\n")
    print(md)
    return EXIT_OK


def cmd_evaluate(a) -> int:
    from .evaluate import evaluate
    evaluate(a.results, a.ground_truth, a.out, a.timings)
    print(f"wrote {a.out}")
    return EXIT_OK


def cmd_benchmark(a) -> int:
    if a.action == "pack":
        from .benchmark import pack
        return pack(a.root, a.out)
    if a.runs < 1:
        raise LynxError(EXIT_USAGE, "--runs must be at least 1")
    from .benchmark import run
    return run(a.root, runs=a.runs, final=a.final)


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="lynxtrace: %(message)s", stream=sys.stderr)
    try:
        a = build_parser().parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else EXIT_USAGE
    try:
        return {"extract": cmd_extract, "validate": cmd_validate, "compare": cmd_compare,
                "evaluate": cmd_evaluate, "benchmark": cmd_benchmark}[a.command](a)
    except LynxError as exc:
        log.error("%s", exc.message)
        return exc.code
    except KeyboardInterrupt:
        return EXIT_USAGE
    except Exception as exc:  # never a traceback on bad input; report and fail
        log.error("unexpected error: %s: %s", type(exc).__name__, exc)
        if os.environ.get("LYNXTRACE_DEBUG"):
            import traceback
            traceback.print_exc()
        return EXIT_UNREADABLE


if __name__ == "__main__":
    sys.exit(main())
