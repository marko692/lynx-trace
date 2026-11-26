# LYNX TRACE v0.1 (proof of concept)

LYNX TRACE reads an IFC building model and returns the building parameters that a parametric façade model needs: floor heights, slab outlines and dimensions, façade segments with their length, orientation, wall support and opening dimensions (length, clear height, area), façade planes across storeys with the total length and area of the open façade, columns along each plane, building height and footprint, true north and geolocation. Every value is computed from the model's geometry and lists the GlobalIds of the IFC elements it came from. A value that cannot be computed is returned as `null` with a reason, never as a guess.

Lynxcraft d.o.o. built this proof of concept for the AMALTEA open call, Challenge 1 ("IFC extraction to inform parametric façade design modelling").

## What it is not

- Not a web application, API, server or database. It is a command-line tool and a Python package.
- Not an AI tool. There are no AI or network calls at run time; the same file always gives the same result.
- It does not edit or write IFC files, does not extract curtain-wall panel detail, and does not map to any third-party design tool.
- **Open façade, opening dimensions, floor heights**: the call's terms. Here the open façade is read as the façade planes (their length and height) and the building's overall length and width; this reading is to be confirmed with the AMALTEA mentor (QUESTIONS.md Q40).
- **Not yet validated on real models.** The synthetic results below show that the code matches its own definitions. They are not evidence of accuracy on real models. Accuracy on real models will only be reported once architects have measured ground truth blind (see `docs/ground-truth-protocol.md`).

## Results

The table below is copied automatically from `results/RESULTS.md` by `lynxtrace benchmark run`.

<!-- RESULTS:BEGIN (written by `lynxtrace benchmark run`; do not edit by hand) -->

**Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models.**

### KPI overview

| KPI | Class S: synthetic | Class A: authored | Class P: public |
|---|---|---|---|
| Dimensional deviation | 0.000 / 0.036 / 0.665 mm; angles 0.0000 / 0.0000 / 0.0000 deg (median / 95th percentile / maximum) | not yet measured | not yet measured |
| Completeness | 100.0 % (mean over 25 models, against ground truth) | not yet measured | self-declared: 93.0 % (mean over 4 models) |
| Traceability | 100.0 % (lowest of 25 models) | not yet measured | 100.0 % (lowest of 4 models) |
| Processing time | 0.82 s median, 0.99 s slowest (25 models) | not yet measured | 2.94 s median, 11.33 s slowest (4 models) |
| Usability without programming | not automatable: see `docs/usability-test.md` | not yet measured (usability test not run) | not applicable |
| Tolerance of modelling conventions | 21 of 21 variants pass against their ground truth | not yet measured | not applicable |


Full tables: [results/RESULTS.md](results/RESULTS.md). Failures: [results/FAILURES.md](results/FAILURES.md).

<!-- RESULTS:END -->

## Install

Python 3.11 or 3.12 on Windows, macOS or Linux (tested on Windows 11 with Python 3.12 only).

```
python -m venv .venv
.venv\Scripts\activate            (Windows)
source .venv/bin/activate         (macOS, Linux)
pip install -e ".[test]"
```

## Run

```
lynxtrace extract MODEL.ifc --out result.json [--deterministic] [--3dm out.3dm] [--report out.html]
lynxtrace validate result.json
lynxtrace compare a.json b.json [--out diff.md]
lynxtrace evaluate --results results/ --ground-truth benchmark/ground_truth/ --out results/RESULTS.md
lynxtrace benchmark run [--runs 3]
```

- `--deterministic` leaves out the timestamp and timings, so two runs give byte-identical files.
- `--3dm` writes the geometry on named layers for Rhino; `--report` writes a single-file HTML plan report.
- Exit codes: 0 success, 1 usage error, 2 unreadable or not an IFC file, 3 unsupported schema.

Supporting tools:

```
python tools/make_fixtures.py          # rebuild the synthetic models and their ground truth
python tools/fetch_public_models.py    # download the four public models (not committed)
python tools/export_3dm.py result.json out.3dm --module 1.5
python -m pytest -q                    # all tests; the network is blocked during tests
```

## Output

One JSON document per model, described by `schema/lynxtrace-0.1.schema.json`. Each value is a value object:

```json
{"value": 13.2, "unit": "m", "method": "Z_top minus Z_base ...", "evidence": ["<GlobalId>", "<GlobalId>"], "confidence": "high"}
{"value": null, "reason": "IfcSite has no RefLatitude", "evidence": ["<GlobalId of IfcSite>"]}
```

Confidence levels and their triggers are in `docs/confidence.md`; every definition is in `docs/definitions.md`.

## Repository

| Path | Contents |
|---|---|
| `src/lynxtrace/` | the package: extraction, evaluation, comparison, reports |
| `schema/` | JSON Schema of the output |
| `grasshopper/` | `core.py` (pure Python) and `lynxtrace_reader.py` (Rhino 8 Grasshopper script, untested in Rhino) |
| `tools/` | fixture generator, public-model fetcher, ground-truth templates, `.3dm` export |
| `benchmark/synthetic/` | 24 synthetic IFC models (S1 to S4 and variants) |
| `benchmark/authored/` | empty: architects add A01 to A04 here |
| `benchmark/public/` | `SOURCES.md`; the downloaded files are not committed |
| `benchmark/ground_truth/` | ground truth per class; authored and public are empty templates |
| `results/` | results JSON, HTML plan reports, RESULTS.md, RESULTS.csv, FAILURES.md |
| `docs/` | definitions, confidence, ground-truth protocol, Grasshopper guide, usability test, known limits |
| `PLAN.md`, `QUESTIONS.md`, `REPORT.md` | plan and progress, open questions and choices, final report |

## Licence

Apache-2.0. Copyright Lynxcraft d.o.o., 2026. See `LICENSE`.
