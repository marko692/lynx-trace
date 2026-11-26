# LYNX TRACE v0.1: proof-of-concept report

Lynxcraft d.o.o., 26 November 2026. This report states only what the evaluation script measured (rule R10).

## 1. What was built

| Item (spec) | Status |
|---|---|
| Python package `lynxtrace` with command line `extract`, `validate`, `compare`, `evaluate`, `benchmark run` | done |
| JSON output format with JSON Schema (draft 2020-12); every output is validated | done |
| Grasshopper reader: `grasshopper/core.py` (pure Python, unit-tested) and `grasshopper/lynxtrace_reader.py` (Rhino 8 Script component, 65 lines) | done; **the component script is untested inside Rhino** |
| `.3dm` exporter (`tools/export_3dm.py`, `extract --3dm`) on named layers | done, tested by reading the file back with rhino3dm |
| Synthetic fixture generator with analytical ground truth (24 models: S1 to S4, ten variants each of S2 and S4) | done |
| Public-model fetcher with sources and licences | written; **the download was not run** (section 3) |
| Ground-truth templates for A01 to A04 and P05 to P08 | done, empty by design (rule R6) |
| Evaluation: RESULTS.md, RESULTS.csv, FAILURES.md, the six KPIs | done |
| Documents: definitions, confidence, ground-truth protocol, Grasshopper guide, usability test, known limits | done |
| Should: static HTML plan report per model | done |

The test suite (`python -m pytest -q`) has 363 tests; all pass, none is skipped or marked as expected to fail. The network is blocked for the whole test session.

## 2. Results by class

The block below is copied automatically from `results/RESULTS.md` by `lynxtrace benchmark run`.

<!-- RESULTS:BEGIN (written by `lynxtrace benchmark run`; do not edit by hand) -->

**Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models.**

### KPI overview

| KPI | Class S: synthetic | Class A: authored | Class P: public |
|---|---|---|---|
| Dimensional deviation | 0.000 / 0.023 / 0.665 mm; angles 0.0000 / 0.0000 / 0.0000 deg (median / 95th percentile / maximum) | not yet measured | not yet measured |
| Completeness | 100.0 % (mean over 24 models, against ground truth) | not yet measured | not yet measured |
| Traceability | 100.0 % (lowest of 24 models) | not yet measured | not yet measured |
| Processing time | 1.03 s median, 1.48 s slowest (24 models) | not yet measured | not yet measured |
| Usability without programming | not automatable: see `docs/usability-test.md` | not yet measured (usability test not run) | not applicable |
| Tolerance of modelling conventions | 20 of 20 variants pass against their ground truth | not yet measured | not applicable |


Full tables: [results/RESULTS.md](results/RESULTS.md). Failures: [results/FAILURES.md](results/FAILURES.md).

<!-- RESULTS:END -->

How to read the class S numbers:

- Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models.
- Every synthetic value is within the synthetic tolerances (1 mm, 0.01 degrees, 0.01 m²). The remaining deviations, up to 0.7 mm, come from the output rounding that the specification prescribes: coordinates are written to 1 mm, so an end point can be up to 0.71 mm (half a millimetre in x and in y) from the exact value; lengths to 1 mm. The computed geometry before rounding matches the generator's values exactly, including the model rotated by 17 degrees and moved 462 km (`rot17`), because the original vertices are restored after the 0.5 mm snap (Q4).
- Processing times are for small synthetic files (7 kB to 320 kB) and include Python start-up. They say nothing about large real models.
- Classes A and P show "not yet measured": no authored model exists yet, no public model was downloaded in this session, and no human ground truth exists for either.

## 3. Failures and their causes

The evaluation found **no failing check** on the 24 synthetic models (`results/FAILURES.md`). The following did not go to plan:

| What | Cause | Effect |
|---|---|---|
| Public models P05 to P08 not downloaded | Running `tools/fetch_public_models.py` was refused by the permission check of the Claude Code session that built this proof of concept. No model was substituted. | Class P has no results. A human runs the fetcher (section 6). |
| P07 Duplex: source page gone | https://www.wbdg.org/node/9165 returned "404 Page Not Found" on 26 Nov 2026; the WBDG site search found no Duplex files. The buildingSMART community repository republishes `Duplex_A_20110907.ifc` and states it was hosted by NIBS from 2009 to 2020. | The fetcher points to that copy. A human must confirm this provenance (Q35). |
| P08 Schependomlaan: repository moved | The repository named in the spec now holds only "Schependomlaan has moved!"; the file is in buildingsmart-community/Community-Sample-Test-Files (Git LFS). | The fetcher points there (Q36). |
| IFC2X3 slab quantity names not verified | The buildingSMART IFC2x3 pages refused the request (HTTP 403). | No quantity cross-check for IFC2X3 files; their slab values are at most medium confidence (Q13). |
| McNeel help for the Grasshopper File Path parameter | docs.mcneel.com returned "Access Denied". | The re-read mechanism is based on the Grasshopper SDK (`GH_FileWatcher`), which was readable; the File Path parameter is not described. |
| Grasshopper component not run | No Rhino available. | A human must run the checklist in `docs/grasshopper.md`. |
| macOS and Linux | Only Windows 11 was available. | Untested on those platforms. |

## 4. Definitions and assumptions that need a human decision

Each item is described in full in `QUESTIONS.md`, with the conservative choice that was implemented.

| # | Question | Choice made |
|---|---|---|
| Q1 | Repository location | own folder `lynx-trace` with its own git repository |
| Q3 | Platforms | code is portable; tested on Windows only |
| Q4 | 0.5 mm snap breaks the synthetic tolerances on rotated plans | snap for the union, then restore the original vertices |
| Q6 | "nearest storey at or below within 0.5 m" | storeys up to 0.5 m above the element's base qualify; highest wins |
| Q7 | elements in a space, building or site | through spaces and aggregates to the storey; otherwise by Z |
| Q8 | Z_base when no FLOOR or BASESLAB slab exists | untyped slabs, medium confidence |
| Q9 | "lowest" slab | lowest top |
| Q10 | which elements set Z_top | all IfcSlab, IfcRoof and roof parts |
| Q11 | storey_count | storeys with a non-LANDING slab |
| Q12 | roof slab hosted on a floor storey | merged into that storey's outline, as specified |
| Q13 | quantity names | IFC4 `Qto_SlabBaseQuantities` Width, GrossArea, NetArea; none for IFC2X3 |
| Q14 | cross-check per slab or per storey | per slab |
| Q15 | thickness "area-weighted most common value" | 1 mm groups, largest area wins, thinner on a tie |
| Q16 | "overlaps at least half of its span" | half of the wall's own span; whole footprint within 0.5 m |
| Q17 | walls with no IsExternal | used by the geometric test, medium confidence |
| Q18 | sign and statistic of the offset | signed, positive outward; median over walls |
| Q19 | façade plane origin and segment order | start point at storey elevation; start at lowest Y then X |
| Q20 | curtain walls without own geometry | union of their parts |
| Q21 | footprint rotation of a near-square | low confidence and a warning |
| Q22 | mullions and the proxy rule | MULLION/PLATE members and curtain-wall parts are not tested |
| Q23 | section of an inclined column | from the bottom footprint |
| Q24 | spans_storeys | storeys with elevation in [base − 0.01, top − 0.01) |
| Q25 | rot17 variant | rotation and offset in the IfcSite placement; true north unchanged |
| Q26 | S4 geometry | façades rotated 12 and 25 degrees from the grid |
| Q27 | units of value objects | m, m2, deg, 1 |
| Q28 | processing time | three runs per model, each a new process |
| Q29 | edges shorter than 0.02 m | collapsed to their midpoint |
| Q30 | collinear merge with two tolerances | both must hold |
| Q31 | Elevation attribute disagrees with placement | warning; top floor-to-floor low confidence |
| Q32 | mesher precision | 0.1 mm linear deflection |
| Q33 | which walls support a storey | any candidate overlapping the storey's height band |
| Q34 | shape of `holes` and `map_conversion` | value objects with object values |
| Q35 | P07 source | buildingSMART community copy, to be confirmed |
| Q37 | public models not downloaded | a human runs the fetcher |

## 5. What a human still has to do

1. **Download the public models** and run the benchmark (commands in section 6). Confirm or reject the P07 source (Q35).
2. **Authored models**: architects model A01 to A04 in real authoring tools and export them to `benchmark/authored/`, with A02 exported from two different tools (naming in `benchmark/authored/README.md`).
3. **Blind ground truth**: architects fill in `benchmark/ground_truth/authored/A01.csv` to `A04.csv` and `public/P05.csv` to `P08.csv`, following `docs/ground-truth-protocol.md`, without seeing any LYNX TRACE output first. Only then do classes A and P get deviation and completeness figures.
4. **Rhino test**: run the checklist in `docs/grasshopper.md` in Rhino 8 and record the result.
5. **Usability test**: run `docs/usability-test.md` with at least one architect who does not program.
6. **Decide the open questions** in section 4 (or confirm the choices), and confirm the IFC2X3 base-quantity names (Q13).
7. Run the tests on macOS and Linux.

No accuracy claim about real models may be made until steps 2 and 3 are done (rule R10).

## 6. Reproduce everything

From the `lynx-trace` folder, with Python 3.11 or 3.12:

```
python -m venv .venv
.venv\Scripts\activate                     (Windows; on macOS or Linux: source .venv/bin/activate)
pip install -e ".[test]"
python -m pytest -q
python tools/make_fixtures.py              (optional: rebuilds the committed synthetic models byte for byte)
python tools/fetch_public_models.py        (downloads P05 to P08 into benchmark/public/)
lynxtrace benchmark run                    (extracts every model three times, evaluates, writes results/)
```

Single model:

```
lynxtrace extract benchmark/synthetic/S2.ifc --out S2.json --deterministic --report S2.html --3dm S2.3dm
lynxtrace validate S2.json
```
