# LYNX TRACE v0.2: proof-of-concept report

Lynxcraft d.o.o., 28 November 2026 (v0.2; the v0.1 report was dated 26 November 2026). This report states only what the evaluation script measured (rule R10). It covers `SPEC.md`, `SPEC_ADDENDUM_1.md` (façade openings and façade planes) and `SPEC_ADDENDUM_2.md` (floor plates, test method, cross-platform). The call's terms are used where they apply: open façade, opening dimensions, floor heights.

## Definition changes of 27 November 2026, and development models

Three definitions changed on **27 November 2026** (addendum 2), after inspecting extractor output on the public models P05 to P08 and before any ground truth existed:

- **B1, floor slabs and roof slabs.** Slabs typed ROOF or parts of an IfcRoof no longer enter a storey's floor plate; they are listed as `roof_slabs` and still count as the slab above. This replaces the Q38 decision of 26 November.
- **B2, one floor plate from several slabs.** Joints up to 0.05 m are closed, and gaps up to 0.60 m where walls cover at least 80 % of the gap and external walls at most half.
- **B3, holes too small to be openings.** Interior rings below 0.01 m² or narrower than 5 mm are filled in and listed in a warning (closes Q39).

Two smaller changes followed on the same day during N6: IFC2X3 slab quantities are now cross-checked (Q13), and a window or door is listed on one façade segment at most (Q73). The addendum's Shoulds followed in N7, also on 27 November: untyped slabs with an inclined top surface are roof slabs (Q75), inclined floor slabs give no thickness (Q76), and windows and doors without a host wall are attached by their position (Q78). Each change, with reason, evidence and the models it affects, is in `docs/definition-changes.md`; every value of P05 to P08 that changed is in the before-and-after table in section 2.

**P05 to P08 are therefore development models, not an untouched test set.** Two further public models, P09 and P10, are held out (section 2).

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
| Synthetic fixture generator with analytical ground truth (31 models: S1 to S4, ten variants each of S2 and S4, `S4_setback`, `S5_roof_slabs` and its roof-parts and untyped variants, `S6_split_slabs` and its two variants), including clear heights, façade planes, floor plates and, on S1, two windows and a door | done |
| Public-model fetcher with sources, licences and pinned SHA-256 hashes | done; P05 to P08 downloaded on 26 Nov 2026 and extracted again with v0.2 on 27 and 28 Nov 2026; held-out P09 and P10 downloaded on 27 Nov 2026 with `--heldout` (size and hash only) |
| Ground-truth templates for A01 to A04, P05 to P08 and the held-out P09 and P10, each with a metadata file for the declared scope | done, empty by design (rule R6) |
| Evaluation: RESULTS.md, RESULTS.csv, FAILURES.md, the six KPIs | done |
| Documents: definitions, confidence, ground-truth protocol, Grasshopper guide, usability test, known limits | done |
| Should: static HTML plan report per model | done; since v0.2 without the unit "1" after counts, with roof slabs dashed and polygons that were not joined in grey, each with its relation |
| Addendum 2, B1 to B3: floor and roof slabs, floor plates from several slabs, small holes ignored | done (definition changes above) |
| Addendum 2, B4: stable list order, `lynxtrace compare --tolerance`, CI workflow for Windows, Ubuntu and macOS | done; **the CI workflow has not run**, because the repository is not published (R11) |
| Addendum 2, B5: declared scope per ground-truth file, totals derived from the measured rows, `PRACTICE:` notes, authoring brief | done |
| Addendum 2, B6: `lynxtrace benchmark pack --out DIR` (IFC files, empty templates, protocol, brief, definitions, hashes; no extractor output) | done |
| Addendum 2, B7: held-out models P09 and P10, `benchmark run --final` guard (git tag `definitions-frozen`, clean tree) and `results/HELDOUT_LOG.md` | done; P09 and P10 fetched as files with their hashes only, **not opened or extracted**; the tag is for a human to set |
| Addendum 2, B8: window and door counts per storey (in the band and attached), IFC2X3 quantity names verified | done |
| Addendum 2, B9: fixtures `S5_roof_slabs` (with a roof-parts variant) and `S6_split_slabs` (two variants), schema `lynxtrace-0.2.schema.json` (0.1 kept), package version 0.2.0, documents | done |
| Addendum 2, Shoulds (N7): roof slabs inferred from an inclined top surface and fixture `S5_roof_slabs_untyped`; no thickness from inclined floor slabs; a second measurer (`<ID>.second.csv`) with the human-to-human deviation in RESULTS.md; windows and doors without a host wall attached by position | done; no second measurement exists yet |

The test suite (`python -m pytest -q`) has 534 tests (410 on 26 November); all pass, none is skipped or marked as expected to fail. The network is blocked for the whole test session.

## 2. Results by class

The block below is copied automatically from `results/RESULTS.md` by `lynxtrace benchmark run`.

<!-- RESULTS:BEGIN (written by `lynxtrace benchmark run`; do not edit by hand) -->

**Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models.**

### KPI overview

| KPI | Class S: synthetic | Class A: authored | Class P: public, development models | Class P: public, held-out models |
|---|---|---|---|---|
| Dimensional deviation | 0.000 / 0.024 / 0.665 mm; angles 0.0000 / 0.0000 / 0.0000 deg (median / 95th percentile / maximum) | not yet measured | not yet measured | not yet measured |
| Completeness | 100.0 % (mean over 31 models, against ground truth) | not yet measured | self-declared: 90.5 % (mean over 4 models) | not yet measured |
| Traceability | 100.0 % (lowest of 31 models) | not yet measured | 100.0 % (lowest of 4 models) | not yet measured |
| Processing time | 0.83 s median, 2.20 s slowest (31 models) | not yet measured | 3.15 s median, 13.82 s slowest (4 models) | not yet measured |
| Usability without programming | not automatable: see `docs/usability-test.md` | not yet measured (usability test not run) | not applicable | not applicable |
| Tolerance of modelling conventions | 25 of 25 variants pass against their ground truth | not yet measured | not applicable | not applicable |

P05 to P08 are development models: definitions B1 to B3 were revised on 27 November 2026 after inspecting extractor output on these models, before any ground truth existed.


Full tables: [results/RESULTS.md](results/RESULTS.md). Failures: [results/FAILURES.md](results/FAILURES.md).

<!-- RESULTS:END -->

How to read the class S numbers:

- Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models.
- Every synthetic value is within the synthetic tolerances (1 mm, 0.01 degrees, 0.01 m²). The remaining deviations, up to 0.7 mm, come from the output rounding that the specification prescribes: coordinates are written to 1 mm, so an end point can be up to 0.71 mm (half a millimetre in x and in y) from the exact value; lengths to 1 mm. The computed geometry before rounding matches the generator's values exactly, including the model rotated by 17 degrees and moved 462 km (`rot17`), because the original vertices are restored after the 0.5 mm snap (Q4).
- Processing times include Python start-up. The synthetic files are small (9 kB to 321 kB). The public models (2.4 MB to 49 MB) took 1.2 s to 13.8 s each with v0.2, median of three runs, on the machine named in `results/RESULTS.md`. Times on this laptop vary with its load: the same P08 extraction took 14 s and 36 s on the same day (`docs/known-limits.md`).

How to read the class P numbers:

- P05 to P08 are **development models**: definitions B1 to B3 were revised on 27 November 2026 after inspecting extractor output on these models, before any ground truth existed. Two further public models, P09 and P10, are held out: a human picks them from `benchmark/public_heldout/CANDIDATES.md`, they are fetched without being opened, and only `lynxtrace benchmark run --final` extracts them, after a human sets the git tag `definitions-frozen` (it refuses otherwise) and with every run logged in `results/HELDOUT_LOG.md`.

- The four public models were extracted without an error and every value carries a GlobalId that resolves in the file (traceability 100 %). Their **dimensional deviation is not yet measured**, because no human ground truth exists yet. Nothing is claimed about their accuracy. Their ground-truth files have no declared scope yet, so RESULTS.md marks them "scope not fixed yet".
- Completeness for class P is **self-declared**: the share of required values that are not null. P07 reaches 67.3 % (84.4 % on 26 November): its lowest storey ("T/FDN", the foundation level) contains no slab, and since B1 its top storey ("Roof") contains only roof slabs, so the slab values of both are null with a reason.
- Observations from reading the v0.2 results, which a human should judge against the ground truth:
  - P05 FZK-Haus and P06 Institute: the attic storeys now report the attic floor slab only (thickness 0.2 m and 0.3 m); the pitched roof slabs are listed as roof slabs (2 and 21).
  - P06 Institute: the height runs from the basement floor ("Keller", −3.0 m), because Z_base is the lowest FLOOR or BASESLAB slab.
  - P07 Duplex: has no TrueNorth, so the IFC default is assumed and all azimuths are low confidence. The two dwellings stay separate polygons, because the walls between them are marked IsExternal TRUE; on "Level 2" they have exactly equal areas and the outline is one of them by sort order (Q74). The storey's slabs include finish-floor layers (wood, ceramic tile) exported as IfcSlab FLOOR.
  - P08 Schependomlaan: four walls ("dakopstand") have no producible geometry and are listed as warnings. Outlines have up to 87 façade segments per storey. Since the IFC2X3 quantity names were verified (Q13), 16 slabs whose quantity-set areas differ from their geometry by 6 % to 100 % make the slab areas of storeys 3 to 6 low confidence; the values come from geometry.
- Opening dimensions and façade planes on the public models (no ground truth yet):
  - Façade planes: P05 8, P06 11, P07 12, P08 144.
  - Clear heights are `null`, with a reason, where nothing lies above the sample points: P06 one segment on storey 3; P08 storey 4 (20 of 48 segments, all on the 80 m² that B2's joints added to that plate), storey 5 (11 of 87) and the roof level "04 dak" (13 of 20). Totals of storeys with a `null` clear height are `null` too (Q43). Since B1 the attic storeys of P05 and P06 have clear heights under their roofs.
  - A few clear heights are large (P06 up to 5.8 m, P08 up to 9.3 m), where the slab above is missing over a double-height space.
  - Existing windows and doors (A3), counted per storey since B8 (in the storey's band; attached to a façade segment): P05 11 of 11 windows and 2 of 5 doors; P06 176 of 206 windows and 0 of 77 doors; P07 1 of 22 windows and 0 of 14 doors; P08 198 of 259 windows and 27 of 205 doors. The counts include interior doors. In P08, 390 of the 464 have no host-wall relationship in the file; since N7, 220 of them are attached by their position within 0.3 m of the slab edge, at medium confidence (Q78). In P05 to P07 every window and door has a host-wall relationship; those not attached sit in walls that do not pass the 0.5 m support test against the slab edge (Q48).
- Class A shows "not yet measured": no authored model exists yet.

### Before and after the definition changes (P05 to P08)

Every value of P05 to P08 that differs between the results of 26 November 2026 (v0.1 with addendum 1, commit `cd469ac`) and those of v0.2 (changed on 27 November, benchmark run on 28 November 2026, including N7), as listed by `tools/before_after.py`. Storeys are matched by GlobalId; counts of list items stand for the lists themselves. Neither column is ground truth. Confidence changes are not listed (the main one: P08 slab areas on storeys 3 to 6 went from medium to low, Q13).

Main causes, worked out in `docs/definition-changes.md`: B1 for the P05 and P06 attic storeys, P07 "Roof" and P08 storeys 3 and 5; B2 joints for P08 storeys 4 and 6; B3 for the P07 "Level 1" and P08 "00 begane grond" holes. Building values follow from the storeys. **One change is not caused by B1 to B3:** P07 "Level 2" (outline vertices, façade segments, opening area) shows the other of two equal dwellings, picked by the sort order of N3 (Q74). The P08 window and door rows follow from B1, Q73 and, mostly, the attachment by position of N7 (Q78).

| Model | Where | Value | v0.1 (26 Nov 2026) | v0.2 (27 and 28 Nov 2026) |
|---|---|---|---|---|
| P05 | building | footprint length (m) | 13 | 12 |
| P05 | building | footprint width (m) | 11 | 10 |
| P05 | building | open façade total length (m) | 92 | 87.2 |
| P05 | building | open façade total area (m²) | 292.45 | 275.08 |
| P05 | storey 2 Dachgeschoss | slab area (m²) | 143 | 99.84 |
| P05 | storey 2 Dachgeschoss | slab gross area (m²) | 143 | 115.64 |
| P05 | storey 2 Dachgeschoss | slab length (m) | 13 | 11.8 |
| P05 | storey 2 Dachgeschoss | slab width (m) | 11 | 9.8 |
| P05 | storey 2 Dachgeschoss | slab thickness (m) | 3.406 | 0.2 |
| P05 | storey 2 Dachgeschoss | holes | 0 | 1 |
| P05 | storey 2 Dachgeschoss | roof slabs listed | 0 | 2 |
| P05 | storey 2 Dachgeschoss | null clear heights | 4 | 0 |
| P05 | storey 2 Dachgeschoss | total opening area (m²) | null | 55.22 |
| P05 | storey 2 Dachgeschoss | windows and doors attached | 0 | 2 |
| P06 | building | footprint length (m) | 44 | 42 |
| P06 | building | footprint width (m) | 19 | 18 |
| P06 | building | façade planes | 18 | 11 |
| P06 | building | open façade total length (m) | 260 | 140 |
| P06 | building | open façade total area (m²) | 1754.92 | 1730.52 |
| P06 | storey 5 Dachgeschoss | slab area (m²) | 632 | 500.4 |
| P06 | storey 5 Dachgeschoss | slab gross area (m²) | 632 | 516 |
| P06 | storey 5 Dachgeschoss | slab length (m) | 44 | 42 |
| P06 | storey 5 Dachgeschoss | slab width (m) | 16 | 14 |
| P06 | storey 5 Dachgeschoss | holes | 0 | 1 |
| P06 | storey 5 Dachgeschoss | roof slabs listed | 0 | 21 |
| P06 | storey 5 Dachgeschoss | null clear heights | 8 | 0 |
| P06 | storey 5 Dachgeschoss | total opening area (m²) | null | 75.06 |
| P07 | building | storey count | 3 | 2 |
| P07 | building | façade planes | 11 | 12 |
| P07 | building | open façade total length (m) | 82.515 | 67.174 |
| P07 | building | open façade total area (m²) | 255.68 | 233.08 |
| P07 | storey 2 Level 1 | holes | 1 | 0 |
| P07 | storey 3 Level 2 | outline vertices | 8 | 9 |
| P07 | storey 3 Level 2 | façade segments | 8 | 9 |
| P07 | storey 3 Level 2 | total opening area (m²) | 124.97 | 125.16 |
| P07 | storey 4 Roof | slab area (m²) | 132.93 | null |
| P07 | storey 4 Roof | slab gross area (m²) | 135.15 | null |
| P07 | storey 4 Roof | slab length (m) | 16.966 | null |
| P07 | storey 4 Roof | slab width (m) | 7.966 | null |
| P07 | storey 4 Roof | slab thickness (m) | 0.457 | null |
| P07 | storey 4 Roof | holes | 2 | null |
| P07 | storey 4 Roof | outline vertices | 4 | null |
| P07 | storey 4 Roof | roof slabs listed | 0 | 1 |
| P07 | storey 4 Roof | façade segments | 4 | 0 |
| P07 | storey 4 Roof | null clear heights | 4 | 0 |
| P08 | building | footprint length (m) | 23.156 | 22.66 |
| P08 | building | footprint width (m) | 21.804 | 21.684 |
| P08 | building | façade planes | 113 | 144 |
| P08 | building | open façade total length (m) | 335.728 | 423.645 |
| P08 | building | open façade total area (m²) | 1090.99 | 1584.57 |
| P08 | storey 2 00 begane grond | holes | 3 | 2 |
| P08 | storey 2 00 begane grond | windows and doors attached | 0 | 83 |
| P08 | storey 3 01 eerste verdieping | slab area (m²) | 340.91 | 331.25 |
| P08 | storey 3 01 eerste verdieping | slab gross area (m²) | 347.63 | 337.97 |
| P08 | storey 3 01 eerste verdieping | slab length (m) | 23.156 | 22.66 |
| P08 | storey 3 01 eerste verdieping | slab width (m) | 21.508 | 20.888 |
| P08 | storey 3 01 eerste verdieping | outline vertices | 62 | 46 |
| P08 | storey 3 01 eerste verdieping | other polygons | 1 | 3 |
| P08 | storey 3 01 eerste verdieping | roof slabs listed | 0 | 18 |
| P08 | storey 3 01 eerste verdieping | façade segments | 62 | 46 |
| P08 | storey 3 01 eerste verdieping | null clear heights | 14 | 0 |
| P08 | storey 3 01 eerste verdieping | total opening area (m²) | null | 249.52 |
| P08 | storey 3 01 eerste verdieping | windows and doors attached | 0 | 88 |
| P08 | storey 4 02 tweede verdieping | slab area (m²) | 220.22 | 299.58 |
| P08 | storey 4 02 tweede verdieping | slab gross area (m²) | 235.59 | 315.9 |
| P08 | storey 4 02 tweede verdieping | slab length (m) | 16 | 21.508 |
| P08 | storey 4 02 tweede verdieping | slab width (m) | 15.216 | 20.336 |
| P08 | storey 4 02 tweede verdieping | holes | 4 | 5 |
| P08 | storey 4 02 tweede verdieping | outline vertices | 20 | 48 |
| P08 | storey 4 02 tweede verdieping | other polygons | 9 | 3 |
| P08 | storey 4 02 tweede verdieping | façade segments | 20 | 48 |
| P08 | storey 4 02 tweede verdieping | null clear heights | 0 | 20 |
| P08 | storey 4 02 tweede verdieping | total opening area (m²) | 168.94 | null |
| P08 | storey 4 02 tweede verdieping | windows and doors attached | 0 | 49 |
| P08 | storey 5 03 derde verdieping | slab area (m²) | 272.53 | 255.66 |
| P08 | storey 5 03 derde verdieping | slab gross area (m²) | 282.17 | 271.2 |
| P08 | storey 5 03 derde verdieping | slab width (m) | 16.232 | 16.112 |
| P08 | storey 5 03 derde verdieping | holes | 5 | 4 |
| P08 | storey 5 03 derde verdieping | outline vertices | 26 | 87 |
| P08 | storey 5 03 derde verdieping | other polygons | 0 | 1 |
| P08 | storey 5 03 derde verdieping | roof slabs listed | 0 | 44 |
| P08 | storey 5 03 derde verdieping | façade segments | 26 | 87 |
| P08 | storey 5 03 derde verdieping | null clear heights | 26 | 11 |
| P08 | storey 5 03 derde verdieping | windows and doors attached | 0 | 5 |
| P08 | storey 6 04 dak | slab area (m²) | 135.37 | 141.35 |
| P08 | storey 6 04 dak | slab gross area (m²) | 140.86 | 146.84 |
| P08 | storey 6 04 dak | other polygons | 1 | 0 |

## 3. Failures and their causes

The evaluation found **no failing check** on the 31 synthetic models (`results/FAILURES.md`). The following did not go to plan:

| What | Cause | Effect |
|---|---|---|
| First download attempt refused | Running `tools/fetch_public_models.py` was first refused by the permission check of the Claude Code session. It ran after the project lead's explicit approval the same day. No model was substituted. | None now; recorded for completeness (Q37). |
| P07 Duplex: source page gone | https://www.wbdg.org/node/9165 returned "404 Page Not Found" on 26 Nov 2026; the WBDG site search found no Duplex files. The buildingSMART community repository republishes `Duplex_A_20110907.ifc` and states it was hosted by NIBS from 2009 to 2020. | Downloaded from that copy, with the project lead's approval (Q35). Evaluators should be told the source changed. |
| P08 Schependomlaan: repository moved | The repository named in the spec now holds only "Schependomlaan has moved!"; the file is in buildingsmart-community/Community-Sample-Test-Files (Git LFS). | The fetcher points there (Q36). |
| IFC2X3 slab quantity names not verified on 26 November | The buildingSMART IFC2x3 pages refused the request (HTTP 403). On 27 November the IFC2x3 TC1 page for IfcSlab could be read. | Names verified and cross-check added (Q13). It lowers the confidence of P08 slab areas on storeys 3 to 6, whose quantity sets disagree with the geometry. |
| Five P08 windows listed on two façade segments each | Found while measuring B8 on 27 November: a slot 0.114 m wide in the storey 5 floor plate puts two parallel segments within 0.5 m of the same wall. | Fixed: an element is listed on the nearest segment only (Q73); the per-storey counts did not change. |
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
| Q12 | roof slab hosted on a floor storey | merged on 26 Nov; **replaced on 27 Nov by B1**: roof slabs are listed apart |
| Q13 | quantity names | IFC4 `Qto_SlabBaseQuantities` Width, GrossArea, NetArea; IFC2X3 NominalWidth, GrossArea, NetArea in any element quantity (verified 27 Nov 2026) |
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
| Q38 | roof slabs in a floor storey | decided by the project lead on 26 Nov 2026 to keep as specified; **re-decided by addendum 2 (B1) on 27 Nov 2026**: roof slabs are listed apart and count as the slab above |
| Q39 | tiny holes from gaps between slabs | **closed by B3** on 27 Nov 2026: rings below 0.01 m² or narrower than 5 mm are not holes |
| Q40 | "total length and width of the open façade" | length and height of each façade plane, plus the building's overall length and width; **to be confirmed with the AMALTEA mentor in month 1** |
| Q41 | what is "the slab above" | any non-LANDING IfcSlab, or an IfcRoof or its parts |
| Q42 | clear height from three samples | smallest value over the quarter points and midpoint |
| Q43 | totals with a missing value | null with a reason, never a partial sum |
| Q44 | plane grouping, length and area | first matching plane; union length; area = sum of length x floor-to-floor |
| Q45 | columns along a plane | within 1.0 m and inside the extent; each element listed; bays from distinct positions |
| Q46 | segment references | 1-based storey index, 0-based segment position |
| Q47 | setback variant | storeys 5 and 6 set back 4 m on the west; terrace roof over the strip |
| Q48 | existing openings | only through the host-wall relationship to a supporting wall |
| Q49 to Q58 | roof parts, inclined elements, schema 0.2, fixture S5, the joining method, relations, gap width, walls for bridges, `slab.joined`, samples in joints | see QUESTIONS.md; the thresholds of B2 (0.05 m, 0.60 m, 80 %) are conventions |
| Q59 to Q62 | what `compare --tolerance` compares, sort keys, its exit code (4), the CI comparison | Ubuntu as reference; CI not run |
| Q63 to Q65 | scope format, rows outside the scope, derived totals | rows outside the scope are listed, not counted; totals are checked against the sum of the measured rows |
| Q66 to Q70 | architect pack, held-out reporting, clean tree for `--final`, fetching held-out models unopened, held-out timings | held-out models are their own column and never merged with P05 to P08 |
| Q71 | façade line at the slab edge or at the outer face of the supporting wall (P05 storey 2 lies 0.1 m inside the storey below) | slab edge, unchanged; **to be confirmed with the AMALTEA mentor in month 1**, with Q40; not implemented |
| Q72 | window and door counts per storey | every IfcWindow and IfcDoor in the storey's band, interior doors included |
| Q73 | a window that qualifies for two segments | listed on the nearest segment only |
| Q74 | two floor polygons of equal area | the stable sort picks one; the other is in `outlines_other` |
| Q75 | when an untyped slab is a roof slab | top surface inclined by more than 5 degrees over more than half of its plan area; a steep untyped ramp counts too |
| Q76 | thickness with inclined floor slabs | they are left out; `null` when they could decide the result |
| Q77 | the second measurer | `<ID>.second.csv`, compared row by row with the same tolerances; not a failing check |
| Q78 | windows and doors without a host wall | attached when the centre lies within 0.3 m of the segment's line; medium confidence |

## 5. What a human still has to do

1. **Authored models**: architects model A01 to A04 in real authoring tools and export them to `benchmark/authored/`, with A02 exported from two different tools (naming in `benchmark/authored/README.md`).
2. **Blind ground truth**: give the measuring architects the folder written by `lynxtrace benchmark pack --out DIR` (IFC files, empty templates, protocol, authoring brief, definitions, hashes; no result, report, `.3dm` or code) and nothing else until they hand in. Each architect first declares the scope in the metadata file (addendum 2, B5). The architects fill in `benchmark/ground_truth/authored/A01.csv` to `A04.csv` and `public/P05.csv` to `P08.csv`, following `docs/ground-truth-protocol.md`, without seeing any LYNX TRACE output first. The public-model results are already in `results/public/`, so whoever measures P05 to P08 must not open that folder before finishing. Only then do classes A and P get deviation and completeness figures.
3. **Rhino test**: run the checklist in `docs/grasshopper.md` in Rhino 8 and record the result.
4. **Usability test**: run `docs/usability-test.md` with at least one architect who does not program.
5. **Decide the open questions** in section 4 (or confirm the choices), in particular the B2 thresholds, Q74 (equal polygons) and why P08's quantity sets disagree with its geometry (Q13).
6. **Confirm the reading of "open façade" and of the façade line with the AMALTEA mentor in month 1** (Q40, Q71).
7. Run the tests on macOS and Linux: the CI workflow is written but has never run.
8. Optionally, have a **second architect** measure some models blind (`<ID>.second.csv`, see the protocol), to show how precisely a human can measure each value.
9. **Freeze the definitions** when they are agreed: set the git tag `definitions-frozen` by hand. Only then does `lynxtrace benchmark run --final` extract the held-out models P09 and P10; every such run is logged in `results/HELDOUT_LOG.md`. Until then no held-out model is opened or extracted.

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
lynxtrace benchmark pack --out DIR         (the folder for the measuring architects; no extractor output)
python tools/fetch_public_models.py --heldout   (downloads P09 and P10, checks size and hash only)
lynxtrace benchmark run --final            (also extracts P09 and P10; refuses without the tag definitions-frozen)
```

Single model:

```
lynxtrace extract benchmark/synthetic/S2.ifc --out S2.json --deterministic --report S2.html --3dm S2.3dm
lynxtrace validate S2.json
lynxtrace compare S2.json other.json --tolerance   (same result within the tolerances; exit code 4 when not)
```
