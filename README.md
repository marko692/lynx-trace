# LYNX TRACE v0.2.1 (proof of concept)

LYNX TRACE reads an IFC building model and returns the building parameters that a parametric façade model needs: floor heights, floor plates and their dimensions (one plate per storey, joined from several slabs where they meet at joints or across internal walls, separated where an external wall stands between them; roof slabs listed apart), façade segments with their length, orientation, wall support and opening dimensions (length, clear height, area), façade planes across storeys with the total length and area of the open façade, columns along each plane, the windows and doors per storey, building height and footprint, true north and geolocation. Every value is computed from the model's geometry and lists the GlobalIds of the IFC elements it came from. A value that cannot be computed is returned as `null` with a reason, never as a guess.

Lynxcraft d.o.o. built this proof of concept for the AMALTEA open call, Challenge 1 ("IFC extraction to inform parametric façade design modelling").

## What it is not

- Not a web application, API, server or database. It is a command-line tool and a Python package.
- Not an AI tool. There are no AI or network calls at run time; the same file always gives the same result.
- It does not edit or write IFC files, does not extract curtain-wall panel detail, and does not map to any third-party design tool.
- **Open façade, opening dimensions, floor heights**: the call's terms. Here the open façade is read as the façade planes (their length and height) and the building's overall length and width; this reading is to be confirmed with the AMALTEA mentor (QUESTIONS.md Q40).
- P05 to P08 are **development models**: definitions B1 to B3 were revised on 27 November 2026 after inspecting extractor output on these models, before any ground truth existed. Two held-out public models (P09, P10) are kept for a final run after the definitions are frozen (`benchmark/public_heldout/`).
- **Not yet validated on real models.** The synthetic results below show that the code matches its own definitions. They are not evidence of accuracy on real models. Accuracy on real models will only be reported once architects have measured ground truth blind (see `docs/ground-truth-protocol.md`).

## Results

The table below is copied automatically from `results/RESULTS.md` by `lynxtrace benchmark run`.

<!-- RESULTS:BEGIN (written by `lynxtrace benchmark run`; do not edit by hand) -->

**Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models.**

### KPI overview

| KPI | Class S: synthetic | Class A: authored | Class P: public, development models | Class P: public, held-out models |
|---|---|---|---|---|
| Dimensional deviation | 0.000 / 0.024 / 0.665 mm; angles 0.0000 / 0.0000 / 0.0000 deg (median / 95th percentile / maximum) | not yet measured | not yet measured | not yet measured |
| Completeness | 100.0 % (mean over 35 models, against ground truth) | not yet measured | self-declared: 90.8 % (mean over 4 models) | not yet measured |
| Traceability | 100.0 % (lowest of 35 models) | not yet measured | 100.0 % (lowest of 4 models) | not yet measured |
| Processing time | 0.80 s median, 1.16 s slowest (35 models) | not yet measured | 3.12 s median, 13.26 s slowest (4 models) | not yet measured |
| Usability without programming | not automatable: see `docs/usability-test.md` | not yet measured (usability test not run) | not applicable | not applicable |
| Tolerance of modelling conventions | 29 of 29 variants pass against their ground truth | not yet measured | not applicable | not applicable |

P05 to P08 are development models: definitions B1 to B3 were revised on 27 November 2026, and C1 and C2 on 28 November 2026, after inspecting extractor output on these models, before any ground truth existed.


Full tables: [results/RESULTS.md](results/RESULTS.md). Failures: [results/FAILURES.md](results/FAILURES.md).

<!-- RESULTS:END -->

## Install

Requires **Python 3.12** (do not use Python 3.11 or 3.13+; `numpy==2.5.5` requires Python ≥ 3.12). Tested on Windows 11, Ubuntu, and macOS with Python 3.12.

1. **Install Python 3.12** (if not already installed) from `https://www.python.org/downloads/release/python-31210/` — scroll to **Files** at the bottom and download **Windows installer (64-bit)** (Windows) or **macOS 64-bit universal2 installer** (Mac). On Windows, tick **"Add python.exe to PATH"** on the first installer screen.
2. **Open a terminal inside the `lynx-trace` folder** (the folder that contains `README.md` and `pyproject.toml` — if unzipping created an extra outer folder, open the inner `lynx-trace` folder):
   - **Windows:** open that folder in File Explorer, click the address bar at the top, type `cmd`, and press Enter. (Use Command Prompt rather than PowerShell, which blocks `.venv\Scripts\activate` by default on Windows 11.)
   - **macOS / Linux:** open Terminal and `cd` into that folder (on Mac you can type `cd `, drag the folder onto the Terminal window, and press Enter).
3. **Create a virtual environment and install:**

Windows (Command Prompt):

```
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
pip install -e ".[test]"
```

If `py` is not recognised, replace the first line with `python -m venv .venv`. If you use PowerShell and activation is blocked, run `.venv\Scripts\python.exe -m pip install -e ".[test]"` and run commands as `.venv\Scripts\lynxtrace.exe ...`.

macOS / Linux:

```
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[test]"
```

(If `python3.12` is not found, check `python3 --version` and use `python3 -m venv .venv` if it is 3.12.)

## Run

Quick start on the sample building (takes 10–30 seconds silently while running, then prints `wrote S2.json` and `wrote S2.html`):

```
lynxtrace extract benchmark/synthetic/S2.ifc --out S2.json --report S2.html
```

All commands (items in `[...]` are optional):

```
lynxtrace extract MODEL.ifc --out result.json [--deterministic] [--3dm out.3dm] [--report out.html]
lynxtrace validate result.json
lynxtrace compare a.json b.json [--out diff.md]
lynxtrace evaluate --results results/ --ground-truth benchmark/ground_truth/ --out results/RESULTS.md
lynxtrace benchmark run [--runs 3] [--final]   (--final also extracts the held-out models; it refuses unless a human has set the git tag definitions-frozen)
lynxtrace benchmark pack --out DIR          (the folder the measuring architects receive: no extractor output)
```

- `--deterministic` leaves out the timestamp and timings, so repeated runs on one machine give byte-identical files.
- `compare A.json B.json --tolerance` compares two results of the same model, for example from two operating systems: it ignores list order and reports only differences above 1 mm, 0.01 degrees or 0.01 m², and every difference in a count, label or null (exit code 4 when it finds any).
- `--3dm` writes the geometry on named layers for Rhino; `--report` writes a single-file HTML plan report. For the live Rhino 8 Grasshopper reader, see `docs/grasshopper.md`.
- Exit codes: 0 success, 1 usage error, 2 unreadable or not an IFC file, 3 unsupported schema, 4 `compare --tolerance` found differences.

Supporting tools:

```
python tools/make_fixtures.py          # rebuild the synthetic models and their ground truth
python tools/fetch_public_models.py    # download the four public models (not committed)
python tools/fetch_public_models.py --heldout   # download the held-out P09 and P10: size and hash checked, file not opened
python tools/before_after.py DIR1 DIR2 [DIR3] --labels A B C   # values that differ between sets of results
python tools/perturb_check.py MODEL.ifc         # values that a last-bit change of the vertices would move (diagnostic)
python tools/export_3dm.py result.json out.3dm --module 1.5
python -m pytest -q                    # all tests; the network is blocked during tests
```

## Output

One JSON document per model, described by `schema/lynxtrace-0.2.schema.json` (`schema/lynxtrace-0.1.schema.json` is kept for v0.1 results; `lynxtrace validate` picks the schema a document declares). Each value is a value object:

```json
{"value": 13.2, "unit": "m", "method": "Z_top minus Z_base ...", "evidence": ["<GlobalId>", "<GlobalId>"], "confidence": "high"}
{"value": null, "reason": "IfcSite has no RefLatitude", "evidence": ["<GlobalId of IfcSite>"]}
```

Confidence levels and their triggers are in `docs/confidence.md`; every definition is in `docs/definitions.md`, and every change to a definition, with its date, in `docs/definition-changes.md`.

## Repository

| Path | Contents |
|---|---|
| `src/lynxtrace/` | the package: extraction, evaluation, comparison, reports |
| `schema/` | JSON Schema of the output |
| `grasshopper/` | `core.py` (pure Python) and `lynxtrace_reader.py` (Rhino 8 Grasshopper script, untested in Rhino) |
| `tools/` | fixture generator, public-model fetcher, ground-truth templates, `.3dm` export, comparison of result sets and the before-and-after table |
| `benchmark/synthetic/` | 35 synthetic IFC models (S1 to S6 and variants) |
| `benchmark/authored/` | empty: architects add A01 to A04 here |
| `benchmark/public/` | `SOURCES.md`; the downloaded files are not committed |
| `benchmark/public_heldout/` | the candidates and the human's choice of held-out models P09 and P10, their sources; the files are not committed and not opened before the definitions are frozen |
| `benchmark/ground_truth/` | ground truth per class; authored and public are empty templates |
| `results/` | results JSON, HTML plan reports, RESULTS.md, RESULTS.csv, FAILURES.md |
| `docs/` | definitions and definition changes, confidence, ground-truth protocol, authoring brief, Grasshopper guide, usability test, known limits |
| `.github/workflows/ci.yml` | tests and result comparison on Windows, Ubuntu and macOS (written, not run: the repository is not published) |
| `PLAN.md`, `QUESTIONS.md`, `REPORT.md` | plan and progress, open questions and choices, final report |

## Licence

Apache-2.0. Copyright Lynxcraft d.o.o., 2026. See `LICENSE`.
