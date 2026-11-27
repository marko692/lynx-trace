# LYNX TRACE v0.1: proof-of-concept report

Lynxcraft d.o.o., 26 November 2026. This report states only what the evaluation script measured (rule R10). It covers `SPEC.md` and `SPEC_ADDENDUM_1.md` (façade openings and façade planes). The call's terms are used where they apply: open façade, opening dimensions, floor heights.

## 1. What was built

| Item (spec) | Status |
|---|---|
| Python package `lynxtrace` with command line `extract`, `validate`, `compare`, `evaluate`, `benchmark run` | done |
| JSON output format with JSON Schema (draft 2020-12); every output is validated | done |
| Addendum A1: opening dimensions per façade segment (length, clear height, floor-to-floor, area, evidence) and per-storey totals | done |
| Addendum A2: façade planes across storeys (extent, length, height, area, storey levels, member segments, columns along, bays) and the open-façade total length and area | done, bays included (Should) |
| Addendum A3 (Should): existing windows and doors per façade segment | done; see section 2 for what it finds on the public models |
| Grasshopper reader: `grasshopper/core.py` (pure Python, unit-tested) and `grasshopper/lynxtrace_reader.py` (Rhino 8 Script component, 69 lines), with per-segment and per-plane outputs | done; **the component script is untested inside Rhino** |
| `.3dm` exporter (`tools/export_3dm.py`, `extract --3dm`) on named layers | done, tested by reading the file back with rhino3dm |
| Synthetic fixture generator with analytical ground truth (25 models: S1 to S4, ten variants each of S2 and S4, and the addendum's `S4_setback`), including clear heights, façade planes and, on S1, two windows and a door | done |
| Public-model fetcher with sources, licences and pinned SHA-256 hashes | done; P05 to P08 downloaded and extracted on 26 Nov 2026 |
| Ground-truth templates for A01 to A04 and P05 to P08 | done, empty by design (rule R6) |
| Evaluation: RESULTS.md, RESULTS.csv, FAILURES.md, the six KPIs | done |
| Documents: definitions, confidence, ground-truth protocol, Grasshopper guide, usability test, known limits | done |
| Should: static HTML plan report per model | done |

The test suite (`python -m pytest -q`) has 410 tests; all pass, none is skipped or marked as expected to fail. The network is blocked for the whole test session.

## 2. Results by class

The block below is copied automatically from `results/RESULTS.md` by `lynxtrace benchmark run`.

<!-- RESULTS:BEGIN (written by `lynxtrace benchmark run`; do not edit by hand) -->

**Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models.**

### KPI overview

| KPI | Class S: synthetic | Class A: authored | Class P: public, development models | Class P: public, held-out models |
|---|---|---|---|---|
| Dimensional deviation | 0.000 / 0.024 / 0.665 mm; angles 0.0000 / 0.0000 / 0.0000 deg (median / 95th percentile / maximum) | not yet measured | not yet measured | not yet measured |
| Completeness | 100.0 % (mean over 30 models, against ground truth) | not yet measured | self-declared: 90.5 % (mean over 4 models) | not yet measured |
| Traceability | 100.0 % (lowest of 30 models) | not yet measured | 100.0 % (lowest of 4 models) | not yet measured |
| Processing time | 1.13 s median, 2.15 s slowest (30 models) | not yet measured | 6.19 s median, 27.63 s slowest (4 models) | not yet measured |
| Usability without programming | not automatable: see `docs/usability-test.md` | not yet measured (usability test not run) | not applicable | not applicable |
| Tolerance of modelling conventions | 24 of 24 variants pass against their ground truth | not yet measured | not applicable | not applicable |

P05 to P08 are development models: definitions B1 to B3 were revised on 27 November 2026 after inspecting extractor output on these models, before any ground truth existed.


Full tables: [results/RESULTS.md](results/RESULTS.md). Failures: [results/FAILURES.md](results/FAILURES.md).

<!-- RESULTS:END -->

How to read the class S numbers:

- Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models.
- Every synthetic value is within the synthetic tolerances (1 mm, 0.01 degrees, 0.01 m²). The remaining deviations, up to 0.7 mm, come from the output rounding that the specification prescribes: coordinates are written to 1 mm, so an end point can be up to 0.71 mm (half a millimetre in x and in y) from the exact value; lengths to 1 mm. The computed geometry before rounding matches the generator's values exactly, including the model rotated by 17 degrees and moved 462 km (`rot17`), because the original vertices are restored after the 0.5 mm snap (Q4).
- Processing times include Python start-up. The synthetic files are small (7 kB to 320 kB). The public models (2.4 MB to 49 MB) took 0.9 s to 5.2 s each, median of three runs, on the machine named in `results/RESULTS.md`.

How to read the class P numbers:

- P05 to P08 are **development models**: definitions B1 to B3 were revised on 27 November 2026 after inspecting extractor output on these models, before any ground truth existed. Two further public models, P09 and P10, are held out: a human picks them from `benchmark/public_heldout/CANDIDATES.md`, they are fetched without being opened, and only `lynxtrace benchmark run --final` extracts them, after a human sets the git tag `definitions-frozen` (it refuses otherwise) and with every run logged in `results/HELDOUT_LOG.md`.

- The four public models were extracted without an error and every value carries a GlobalId that resolves in the file (traceability 100 %). Their **dimensional deviation is not yet measured**, because no human ground truth exists yet. Nothing is claimed about their accuracy.
- Completeness for class P is **self-declared**: the share of required values that are not null. P07 reaches 84.4 % because its lowest storey ("T/FDN", the foundation level) contains no slab, so its slab values are null with a reason.
- Observations from reading the results, which a human should judge against the ground truth (section 4, Q38 and Q39):
  - P05 FZK-Haus: the attic storey "Dachgeschoss" contains the pitched roof slabs. By definition 7.3 they join that storey's outline, and their "thickness" (vertical extent) is 3.406 m. A warning flags the spread.
  - P06 Institute: the height runs from the basement floor ("Keller", −3.0 m), because Z_base is the lowest FLOOR or BASESLAB slab.
  - P07 Duplex: has no TrueNorth, so the IFC default is assumed and all azimuths are low confidence. One storey shows a hole of about 0 m²: a sliver 56 mm long and 0.43 mm wide between two slabs, which snapping to the 0.5 mm grid did not close. That storey's slabs also include finish-floor layers (wood, ceramic tile) exported as IfcSlab FLOOR.
  - P08 Schependomlaan: four walls ("dakopstand") have no producible geometry and are listed as warnings; outlines have up to 62 façade segments per storey.
- Opening dimensions and façade planes on the public models (no ground truth yet):
  - Façade planes: P05 8, P06 18, P07 11, P08 113 (P08 has many short outline edges).
  - Clear heights are `null`, with a reason, where roof slabs sit in the storey itself: then the roof is "this storey's slab" and nothing lies above it (P05 attic storey, P06 "Dachgeschoss" with 21 ROOF slabs, P08 storey 5 with 44 ROOF slabs). This is the Q38 question again. P08's top storey "04 dak" is the roof level itself (its slabs are typed FLOOR), so 13 of its 20 segments correctly have nothing above. Totals of storeys with a `null` clear height are `null` too (Q43).
  - A few clear heights are large (P06 up to 5.8 m, P08 up to 9.3 m), where the slab above is missing over a double-height space.
  - Existing windows and doors (A3) listed: P05 11 of 16, P06 176 of 283, P07 1 of 38, P08 0 of 464. In P08, 390 of the 464 have no host-wall relationship in the file; in P07 and P08 most of the rest sit in walls that do not pass the 0.5 m support test against the slab edge of their storey (for example where partial or finish-floor slabs make the outline). A3 needs both the relationship and the support test (Q48).
- Class A shows "not yet measured": no authored model exists yet.

## 3. Failures and their causes

The evaluation found **no failing check** on the 24 synthetic models (`results/FAILURES.md`). The following did not go to plan:

| What | Cause | Effect |
|---|---|---|
| First download attempt refused | Running `tools/fetch_public_models.py` was first refused by the permission check of the Claude Code session. It ran after the project lead's explicit approval the same day. No model was substituted. | None now; recorded for completeness (Q37). |
| P07 Duplex: source page gone | https://www.wbdg.org/node/9165 returned "404 Page Not Found" on 26 Nov 2026; the WBDG site search found no Duplex files. The buildingSMART community repository republishes `Duplex_A_20110907.ifc` and states it was hosted by NIBS from 2009 to 2020. | Downloaded from that copy, with the project lead's approval (Q35). Evaluators should be told the source changed. |
| P08 Schependomlaan: repository moved | The repository named in the spec now holds only "Schependomlaan has moved!"; the file is in buildingsmart-community/Community-Sample-Test-Files (Git LFS). | The fetcher points there (Q36). |
| IFC2X3 slab quantity names not verified | The buildingSMART IFC2x3 pages refused the request (HTTP 403). | No quantity cross-check for IFC2X3 files; their slab values are at most medium confidence (Q13). |
| McNeel help for the Grasshopper File Path parameter | docs.mcneel.com returned "Access Denied". | The re-read mechanism is based on the Grasshopper SDK (`GH_FileWatcher`), which was readable; the File Path parameter is not described. |
| Grasshopper component not run | No Rhino available. | A human must run the checklist in `docs/grasshopper.md`. |
| macOS and Linux | Only Windows 11 was available here. An independent review on 27 November 2026 reran the 26 November version on Ubuntu: 410 tests passed, fixtures byte-identical, 0 failing checks, 25 of 29 result files identical (the four differences are explained in `docs/known-limits.md`). | The version after addendum 2 has not been compared across systems; `.github/workflows/ci.yml` (Windows, Ubuntu, macOS; Python 3.11 and 3.12; comparison with `compare --tolerance`) is written but has not run, because the repository is not published (R11). |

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
| Q35 | P07 source | buildingSMART community copy, approved by the project lead on 26 Nov 2026 |
| Q38 | roof slabs in a floor storey | **decided by the project lead on 26 Nov 2026: keep as specified** (they join the outline, thickness = vertical extent, with a warning; clear heights above them are null); revisit with blind ground truth |
| Q39 | tiny holes from gaps between slabs | kept as specified: every interior ring is a hole |
| Q40 | "total length and width of the open façade" | length and height of each façade plane, plus the building's overall length and width; **to be confirmed with the AMALTEA mentor in month 1** |
| Q41 | what is "the slab above" | any non-LANDING IfcSlab, or an IfcRoof or its parts |
| Q42 | clear height from three samples | smallest value over the quarter points and midpoint |
| Q43 | totals with a missing value | null with a reason, never a partial sum |
| Q44 | plane grouping, length and area | first matching plane; union length; area = sum of length x floor-to-floor |
| Q45 | columns along a plane | within 1.0 m and inside the extent; each element listed; bays from distinct positions |
| Q46 | segment references | 1-based storey index, 0-based segment position |
| Q47 | setback variant | storeys 5 and 6 set back 4 m on the west; terrace roof over the strip |
| Q48 | existing openings | only through the host-wall relationship to a supporting wall |

## 5. What a human still has to do

1. **Authored models**: architects model A01 to A04 in real authoring tools and export them to `benchmark/authored/`, with A02 exported from two different tools (naming in `benchmark/authored/README.md`).
2. **Blind ground truth**: give the measuring architects the folder written by `lynxtrace benchmark pack --out DIR` (IFC files, empty templates, protocol, authoring brief, definitions, hashes; no result, report, `.3dm` or code) and nothing else until they hand in. Each architect first declares the scope in the metadata file (addendum 2, B5). The architects fill in `benchmark/ground_truth/authored/A01.csv` to `A04.csv` and `public/P05.csv` to `P08.csv`, following `docs/ground-truth-protocol.md`, without seeing any LYNX TRACE output first. The public-model results are already in `results/public/`, so whoever measures P05 to P08 must not open that folder before finishing. Only then do classes A and P get deviation and completeness figures.
3. **Rhino test**: run the checklist in `docs/grasshopper.md` in Rhino 8 and record the result.
4. **Usability test**: run `docs/usability-test.md` with at least one architect who does not program.
5. **Decide the open questions** in section 4 (or confirm the choices), in particular Q39 (tiny holes) raised by the public models, and confirm the IFC2X3 base-quantity names (Q13).
6. **Confirm the reading of "open façade" with the AMALTEA mentor in month 1** (Q40).
7. Run the tests on macOS and Linux.

No accuracy claim about real models may be made until steps 1 and 2 are done (rule R10).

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
