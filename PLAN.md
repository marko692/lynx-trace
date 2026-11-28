# LYNX TRACE v0.1: plan and progress

Specification: `SPEC.md`. Rules: `CLAUDE.md`. Open questions: `QUESTIONS.md`.

## Environment (checked in M0, 26 November 2026)

| Item | Value |
|---|---|
| OS | Windows 11 Home 10.0.26300, 8 logical CPUs |
| Python | 3.12.10 (`.venv`) |
| ifcopenshell | 0.9.0.post1 |
| shapely | 2.2.0 |
| numpy | 2.5.5 |
| jsonschema | 4.26.0 |
| pytest | 9.2.0 |
| rhino3dm | 8.35.0 |
| git | 2.54.0 |

Not available: macOS, Linux, Rhino, Grasshopper.

## Documentation checked (R12)

IfcOpenShell (docs.ifcopenshell.org, 0.9.0post1 build, plus installed docstrings):

- `ifcopenshell.api.run` is deprecated ("Do not use this function"). Use `ifcopenshell.api.<module>.<function>(file, ...)`. Signatures of every authoring function used were printed from the installed package.
- Geometry settings use string names: `settings.set("use-world-coords", True)`. The page says "Internally IfcOpenShell uses meters"; `convert-back-units` (default false) would multiply results back into project units.
- `ifcopenshell.util.unit.calculate_unit_scale(file)` returns the factor from project units to SI (0.001 for millimetres).
- `ifcopenshell.util.geolocation.get_true_north` returns an angle, anticlockwise positive; `get_grid_north` likewise; `get_crs` returns the IfcProjectedCRS (IFC4) or the `ePSet_ProjectedCRS` property set (IFC2X3). `dms2dd(d, m, s, us)` converts compound angles.
- `ifcopenshell.api.georeference.edit_true_north` writes TrueNorth on every IfcGeometricRepresentationContext, not only the main one.
- Iterator result order is not documented as stable. Results are keyed and sorted by GlobalId.

Probe results (scratch script, then fixed as tests in M1 and M2):

- A slab 0.25 m thick in a millimetre project stores `Depth=250.0`; the engine returns a 0.25 m extent. Geometry output is in metres.
- With `use-world-coords` true, the placement is baked into the vertices and the shape matrix is identity.
- `ifcopenshell.api.unit.assign_unit(file)` with no arguments assigns millimetres. Fixtures always pass explicit units.

Rhino 8 (developer.rhino3d.com):

- Script component: inputs and outputs are added with the zoomable interface; outputs are set by assigning variables of the same name; Item, List and Tree access; `# env: <folder>` adds a folder to `sys.path`.
- RhinoCommon constructors confirmed: `Point3d(x, y, z)`, `Line(Point3d, Point3d)`, `Plane(origin, normal)`, `Rectangle3d(plane, w, h)`, `PolylineCurve(points)`.
- Re-reading a changed file (M6): Grasshopper SDK `GH_FileWatcher.CreateFileWatcher(path, GH_FileWatcherEvents.Changed, FileChangedSimple)`, `GH_Document.ScheduleSolution`, `GH_DocumentObject.ExpireSolution(recompute)` and `RhinoApp.InvokeOnUiThread(Delegate, params object[])` read on developer.rhino3d.com. The docs.mcneel.com File Path help page could not be retrieved.

## Milestones

| | Content | Status |
|---|---|---|
| M0 | PLAN.md, CLAUDE.md, QUESTIONS.md, environment check, documentation read, repository skeleton | done |
| M1 | Fixture generator with analytical ground truth for S1 and S2, JSON Schema, output skeleton | done |
| M2 | Units, storeys, building height, orientation, geolocation | done |
| M3 | Slabs and façade segments. Fixtures S3 and S4 and all variants | done |
| M4 | Columns and the proxy rule | done |
| M5 | Evaluate, compare and benchmark run. Public models fetched and extracted | done, except the download (Q37) |
| M6 | Grasshopper reader, `.3dm` export, documents | done (reader untested in Rhino) |
| M7 | Should: static HTML plan report | done |
| M8 | Hardening, README, REPORT.md | done |

## Design outline

- `io` opens the file, checks the schema, maps failures to exit codes 2 and 3.
- `geometry` runs the IfcOpenShell iterator once for the classes that matter (IfcSlab, IfcRoof, IfcWall, IfcCurtainWall, IfcPlate, IfcMember, IfcColumn, IfcBuildingElementProxy) in world coordinates, and keeps per-element meshes keyed by GlobalId. Plan projection, snapping, union and minimum rotated rectangles live here.
- `storeys`, `slabs`, `facades`, `columns`, `orientation`, `geolocation` each turn meshes and attributes into value objects.
- `evidence` builds value objects and checks that every GlobalId resolves. `confidence` holds the trigger rules.
- `output` assembles the document, rounds on output only, and validates against the schema.
- `evaluate` is the only module that reads ground truth (R8).
- `tools/make_fixtures.py` imports `ifcopenshell` only, never `lynxtrace` (R7). A test enforces this by scanning its imports.

## Synthetic fixture design (to be confirmed in M1 and M3)

- Storey elevation = top of that storey's floor slab. Slabs hang below the storey elevation by their thickness.
- Roofs are IfcRoof elements with their own body, contained in the top storey. Building height = roof top minus top of the lowest floor slab.
- S2: curtain walls on the two long façades (south and north), solid external walls on the two short façades, so that the `noext` variant has something to measure. Columns at x = 6, 12, 18 and y = 0.3, 6.0, 11.7, 0.4 m square, as in the specification's example.
- S3: L-shape, five storeys, a slab opening (hole), one double-height column (spans two storeys), one circular column.
- S4: six storeys, façades at 12 and 25 degrees, one inclined column.

## Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Snapping to 0.5 mm breaks the 0.01 m² and 0.01 degree tolerances on rotated plans | Variant failures caused by our own method | Restore original vertices after the union (Q4); tests on `rot17` and S4 |
| OpenCASCADE triangulation or booleans at large coordinates (462000, 101000) lose precision | `rot17` fails | Measured, not hidden; if it fails it stays in FAILURES.md with the cause |
| Public model links have moved (WBDG Duplex page is old) | P07 or P08 missing | Stop and report, no substitutes (spec 9.3) |
| Quantity-set names differ between IFC2X3 and IFC4 | False cross-check disagreements | Look up names in the buildingSMART templates shipped with IfcOpenShell and in the IFC2X3 base-quantity agreement; record in Q13 |
| Grasshopper script cannot be run here | Untested component | Keep it under 80 lines, put all logic in `grasshopper/core.py` with unit tests, say plainly in REPORT.md that a human must test it |
| Real models carry roofs, stairs, mullions and proxies that the synthetic set does not | Unexpected values on P models | Known limits listed; no accuracy claim on real models (R10) |
| Only Windows available | Cross-platform claim unproven | Say so in REPORT.md |
| Processing-time median needs three runs per model | Benchmark takes longer | `--runs` option, default 3 |

## Progress log

- M0 (26 Nov 2026): environment checked, documentation read, skeleton, CLAUDE.md, QUESTIONS.md, PLAN.md.
- M1 (26 Nov 2026): fixture generator for all 24 synthetic models (S1 to S4 and the ten variants of S2 and S4, written in one go because they share one builder), analytical ground truth, JSON Schema, output module. All fixtures pass IfcOpenShell schema validation.
- M2 and M3 (26 Nov 2026, one commit): extraction pipeline and command line; units, storeys, building height, true north, geolocation, map conversion; slabs and façade segments with wall support; comparison with ground truth. All 24 synthetic fixtures meet the synthetic tolerances for building, site, storey, slab and façade values. Bad input (empty, text, truncated, binary, missing, unsupported schema) exits with code 2 or 3 and no traceback. Truncation is detected by the missing END-ISO-10303-21 terminator, because IfcOpenShell parses a truncated file without error.
- M4 (26 Nov 2026): columns, proxy rule, mullion exclusion (Q22), inclined columns (Q23), storey spans (Q24). All 24 synthetic fixtures meet the synthetic tolerances in every parameter group.
- M5 (26 Nov 2026): `evaluate`, `compare` and `benchmark run`; RESULTS.md, RESULTS.csv and FAILURES.md; empty ground-truth templates for A01 to A04 and P05 to P08; `benchmark/authored/README.md`; `tools/fetch_public_models.py` with sources and licences in `benchmark/public/SOURCES.md`. The source pages for P07 (WBDG, 404) and P08 (moved repository) had changed; see Q35 and Q36. The download itself was refused by the session's permission check, so no public model has been extracted yet (Q37). Class S: 24 of 24 models pass every check, 20 of 20 variants pass.
- M6 (26 Nov 2026): `grasshopper/core.py` (pure Python, unit-tested), `grasshopper/lynxtrace_reader.py` (65 lines, untested in Rhino), `.3dm` export (`tools/export_3dm.py`, `extract --3dm`), documents: definitions, confidence, ground-truth protocol, Grasshopper guide, usability test, known limits. Re-reading a changed file: the component re-reads on every solution; the Grasshopper SDK's `GH_FileWatcher` (checked on developer.rhino3d.com) expires it when the file changes; the `reload` Button is the manual fallback. The McNeel help page for the File Path parameter could not be retrieved.
- M7 (26 Nov 2026): static HTML plan report (`lynxtrace extract --report`, and one per model in `results/<class>/<id>.html` from `benchmark run`): one file, inline SVG, no scripts, no external resources, light and dark colour schemes.
- M8 (26 Nov 2026): LF line endings for every generated text file; robustness tests (empty project, storey without slabs, slab outside every storey, IFC4X3, column without body); README and REPORT, whose results blocks are copied from RESULTS.md by `benchmark run`. Clean-checkout check: a fresh `git clone` ran `benchmark run` and reproduced all 48 committed result files (JSON and HTML) byte for byte; only timings differ. 363 tests pass, none skipped.

- Addendum 1, Shoulds (26 Nov 2026): `bays` per façade plane; existing windows and doors per segment (A3, Q48), with two windows and a door added to fixture S1 and their ground truth. On the public models A3 lists 11 of 16 (P05), 176 of 283 (P06), 1 of 38 (P07), 0 of 464 (P08): most P08 windows have no host-wall relationship in the file.

## Open at the end of v0.1

See REPORT.md sections 3 and 5: public models to download (Q37) and P07 provenance to confirm (Q35); authored models and blind ground truth; Rhino test of the component; usability test; open questions; macOS and Linux.
- After v0.1 (26 Nov 2026): with the project lead's approval the four public models were downloaded (hashes pinned in `tools/fetch_public_models.py`) and `benchmark run` extracted them: no extraction failure, traceability 100 %, 0.9 s to 5.2 s per model, self-declared completeness 84.4 % to 100 %. Deviation stays "not yet measured" until blind ground truth exists. Two definition questions raised by these models are recorded as Q38 and Q39.
- Addendum 1, Musts (26 Nov 2026): opening per façade segment (length, clear height, floor-to-floor, area, evidence) and per-storey totals; façade planes across storeys with `columns_along` and `bays`; open-façade totals; schema, evaluation (`facade.opening_height`, `facade.plane`, `facade.plane.length`, totals), compare, HTML report; generator ground truth for clear heights and planes; new variant `S4_setback`; Grasshopper plane surfaces, plane lines and plane panels; `.3dm` layers; documents and templates. Questions Q40 to Q47. 25 synthetic models, 21 of 21 variants pass. On P05 and P08, roof slabs inside floor storeys blank some clear heights (Q38 update).

## v0.2: addendum 2 (floor plates, test method, cross-platform), plan of 27 November 2026

Specification: `SPEC.md`, `SPEC_ADDENDUM_1.md`, `SPEC_ADDENDUM_2.md` (this one wins where they differ). Rules R1 to R13 stand. Rule R8 as the addendum applies it: no target value exists for any real model; success is measured on the synthetic fixtures; for P05 to P08 the report states what changed.

| | Content (addendum section) | Status |
|---|---|---|
| N1 | Floor slabs and roof slabs (B1 Musts), small holes ignored (B3), fixture `S5_roof_slabs` and its roof-parts variant, schema 0.2 started | done |
| N2 | One floor plate from several slabs (B2), fixture `S6_split_slabs` and two variants | done |
| N3 | Same result on every operating system (B4): stable order, `compare --tolerance`, causes of finding 5, CI workflow file, wording | done (CI written, not run) |
| N4 | Ground truth an architect can finish (B5 Musts) and the architect pack (B6) | done |
| N5 | Development and held-out models (B7): candidates, `--final` guard, log; fetching waits for the human's choice | done; waiting for the choice of P09 and P10 |
| N6 | Report and reader (B8 Musts), fixtures, schema 0.2 and documents (B9), full benchmark run, before-and-after table || done |
| N7 | Shoulds, only after N1 to N6 pass: B1 inferred roof and inclined-slab thickness with the `S5` no-type variant; B5 second measurer; B8 geometric attachment of windows and doors || done |

One commit per milestone, tests with the code. The "Done when" list of the addendum needs N7 as well, because the `S5` no-type variant tests a B1 Should.

### N1: floor slabs, roof slabs, small holes

- `storeys.py`/`slabs.py`: classify every IfcSlab. Roof slab: predefined type ROOF (occurrence or type object), or a part of an IfcRoof through IfcRelAggregates (any aggregate ancestor that is an IfcRoof). Floor slab: every other IfcSlab except LANDING.
- Storey slab values, façade segments, façade planes and the footprint use floor slabs only. Roof slabs keep setting Z_top and the top floor-to-floor, and stay candidates for "the slab above" (Q41 unchanged).
- A storey with only roof slabs: slab values `null` with "the storey contains only roof slabs"; not counted in `storey_count`.
- New per-storey list `roof_slabs`: GlobalId and plan outline (exterior ring of the slab's own projection).
- Clear height: the ray-cast also returns the hit triangle; if the face hit from below is inclined more than 1 degree, confidence is at most medium and the method says the height holds at the sample points only.
- B3: an interior ring is ignored when its area is below 0.01 m² or when an inward buffer of 0.0025 m makes it vanish (narrower than 5 mm). Ignored rings are filled into the net area, not counted, and listed in a `HOLE_IGNORED` warning with their size.
- Fixture `S5_roof_slabs` (generator, analytic ground truth, R7): two storeys; the upper storey holds one FLOOR slab and two pitched slabs typed ROOF with an overhang (extrusions in tilted planes). Ground truth: storey 2 outline = the floor slab only; Z_top = ridge; clear heights under the sloped underside from the roof planes' equations at the sample points; `roof_slabs` count. Variant `S5_roof_slabs_roofparts`: the same two slabs untyped as parts of an IfcRoof.
- Schema `lynxtrace-0.2.schema.json` (copy of 0.1 plus `roof_slabs`), output `"schema": "lynxtrace/0.2"`, package 0.2.0; the 0.1 schema file is kept and `validate` checks a document against the version it declares. The Grasshopper core accepts 0.1 and 0.2.
- QUESTIONS.md: Q38 decided again by the project lead on 27 November 2026 (the hand-over date), with the addendum's reason; Q39 closed by B3.

### N2: one floor plate

- The five outcomes of B2: union into parts; joints closed by a closing at 0.05 m (mitre joins) keeping only added pieces that touch two or more parts; wall gaps by a closing at 0.60 m keeping a bridge only if wall footprints cover at least 80 % of it; no bridge where walls with IsExternal TRUE make up more than half of its covered area; the largest polygon is the floor plate. Walls: every IfcWall and IfcCurtainWall overlapping the storey's band, any IsExternal value, any storey.
- The floor plate's vertices are put back to the original slab vertices within the snap distance, as in v0.1 (Q4), so buffering adds no noise.
- Output: `slab.joined` (counts of joint and wall-gap bridges, largest gap, wall GlobalIds); `outlines_other` as objects with `ring`, `area`, `relation`, `evidence`; façade segments along a bridge add its walls to their evidence (the storey's slabs are already listed). Confidence: joints do not lower it; wall-gap bridge sets the new trigger `slabs_joined_across_wall` (medium); a bridge whose walls have no IsExternal sets `ambiguous` (low) and a `SLAB_JOINED_UNKNOWN_WALL` warning.
- Fixture `S6_split_slabs`: precast strips with 10 mm joints; a second zone beyond a 0.2 m internal wall; a porch beyond a 0.3 m wall with IsExternal TRUE; a 30 mm notch that stays; a 50 by 50 mm hole that is ignored; a 1.0 by 1.0 m shaft that is kept. All rectangles share their edges' lines so the ground truth stays analytic. Variants: walls without IsExternal (porch joined, low confidence); a 0.3 m gap with no wall (zone not joined, "gap not covered by a wall").
- New ground-truth parameters for the generator: `slab.joined.joints`, `slab.joined.wall_gaps`, `slab.joined.largest_gap`, `slab.outlines_other.count`, `slab.outlines_other.relation`.

### N3: same result on every operating system

- Stable order: every element list sorted by coordinates rounded to 3 decimals, then GlobalId (columns, existing openings, roof slabs, plane `columns_along`); `outlines_other` by area rounded to 0.01 m², then rounded centroid; the outline's start vertex chosen on 3-decimal rounding.
- `lynxtrace compare A.json B.json --tolerance`: items with a GlobalId (columns, existing openings, roof slabs) matched by GlobalId; segments, planes and other outlines by position; list order ignored; reports every difference above 1 mm, 0.01 degrees or 0.01 m², and every difference in a count, label or `null`; exit 0 only when none.
- Finding 5: work out, on this machine, why `S3` `fill_ratio` can differ (tessellation of the round column) and why P08 can have 112 or 113 planes (a pair of segments near the 0.1 degree or 10 mm grouping threshold), and write both into `docs/known-limits.md`. No tolerance is widened.
- `.github/workflows/ci.yml`: Windows, Ubuntu, macOS × Python 3.11, 3.12; tests, fixture regeneration byte for byte, synthetic benchmark; a final job runs `compare --tolerance` across the three systems and stores the report. It never fetches public or held-out models. The file is written, not pushed (R11).
- Wording: "byte-identical on repeated runs on one machine"; across systems only what a comparison measured, with its date (the review of 27 November 2026 until CI has run).

### N4: ground truth an architect can finish, and the pack

- `scope` and `scope_fixed_on` in every `<ID>.meta.json` (generator writes "everything" for synthetic models). The evaluator reads the scope, rejects rows outside it (listed, not evaluated), counts unmatched extractor items only inside it, and takes completeness denominators from it; RESULTS.md prints each model's scope.
- Default scopes by rule: authored = everything; public and held-out = all building and storey values, all columns, segments and opening heights of the ground storey and the highest storey with a floor slab (both named by the architect in the metadata before measuring), the planes containing those segments, existing openings on one named façade of the lower storey.
- No derived rows: the four total parameters leave the templates, the protocol and the generator's ground truth; the evaluator sums the human's own rows when the scope covers every segment involved, otherwise "not evaluated".
- `PRACTICE:` notes collected under "Definition notes from the measuring architects" in RESULTS.md.
- `docs/authoring-brief.md` for the architects who model A01 to A04.
- `lynxtrace benchmark pack --out DIR`: IFC files to be measured (authored, public, held-out), empty templates with metadata, protocol, authoring brief, definitions, SHA-256 list; no result, report, `.3dm` or code. A test checks the folder's contents.

### N5: development and held-out models

- P05 to P08 labelled **development models** in RESULTS.md, REPORT.md and README.md, with the addendum's sentence.
- `benchmark/public_heldout/` (git-ignored), IDs P09 and P10, `CANDIDATES.md` with at least four candidates (source address, licence, authoring tool, building type, file size), found first in the sources already allowed (STEP Tools listing, the buildingSMART repositories that P07 and P08 moved to). Authoring tool and size are taken from listings and READMEs, not from opening the files. Anything else needs a question first (R11).
- `benchmark run` skips held-out models; `benchmark run --final` includes them, refuses if `git status --porcelain` is not empty or the tag `definitions-frozen` is missing, and appends date, commit and hashes to `results/HELDOUT_LOG.md` (first run, then repeats). A test checks the refusal.
- `docs/definition-changes.md` and the rule that, after the tag, a definition change needs an entry there. The tag itself is set by a human.
- Fetching P09 and P10 waits until a human picks two candidates.

### N6: report, reader, documents, full run

- HTML report: no unit after dimensionless values; `outlines_other` in grey and roof slabs dashed in the plan, with their relation; per storey the number of windows and doors in the storey band and how many were attached (numbers into RESULTS.md and known limits).
- IFC2X3 base-quantity names checked in the documentation (Q13, R12), with the browser if the direct fetch is refused again.
- `docs/definition-changes.md` entries for B1 to B3; definitions, known limits, protocol, README, REPORT updated; REPORT gets a before-and-after table for every P05 to P08 value that B1 to B3 changed (computed from the committed 26 November results and the new run).
- New open question beside Q40, not implemented: façade line at the slab edge or at the outer face of the supporting wall (P05 storey 2 lies 0.1 m inside the storey below).
- Full benchmark run, results committed.

### N7: Shoulds

- B1: an untyped slab whose top surface is inclined more than 5 degrees over more than half of its plan area becomes a roof slab (medium, `SLAB_INFERRED_ROOF`); a floor slab inclined more than 1 degree gets `thickness: null`. Variant `S5_roof_slabs_untyped`.
- B5: `<ID>.second.csv` and the human-to-human deviation in RESULTS.md.
- B8: windows and doors without a host-wall relationship attached by geometry (centre within 0.3 m of the segment line, inside the band), medium confidence.

### Risks for v0.2

| Risk | Effect | Mitigation |
|---|---|---|
| The 0.60 m closing can create pieces at concave corners that touch two parts without being a gap | Wrong bridges on real models | Wall-cover rule (80 %), external-wall rule; S6 tests both; report counts and walls in `slab.joined` |
| Buffering adds floating-point vertices | Noise in outlines, cross-platform drift | Restore original vertices after joining; sort keys on 3 decimals |
| CI cannot run here (no push, R11), and macOS wheels for the pinned packages are unverified | Cross-platform claim still unmeasured | Workflow written and checked locally for syntax; REPORT says it has not run |
| Grouping thresholds (0.1 degree, 10 mm) decide on noisy geometry | Plane counts differ between systems (finding 5) | Explained in known limits, not hidden or widened |
| Held-out candidates need metadata without opening the files | Thin candidate descriptions | Use listings and READMEs; say "not stated" where they are silent |
| Schema change to 0.2 breaks readers of 0.1 results | Grasshopper reader, compare | Both versions accepted; 0.1 schema kept |
| Changing definitions after looking at P05 to P08 | Those models are no longer an untouched test set | Labelled development models; held-out P09 and P10 extracted only with `--final` after the tag |

### Questions to record as the work reaches them

Q38 decided again (N1); Q39 closed by B3 (N1); roof part = any IfcRoof aggregate ancestor (N1); inclination of the element above taken from the hit face (N1); the B2 method in Shapely, its touch tolerance and how each other outline's relation is chosen (N2); wall cover measured as area of the union of wall footprints inside the bridge (N2); sort keys (N3); `compare --tolerance` matching rules (N3); scope format and how the architect names the façade for openings (N4); totals removed from synthetic ground truth too (N4); what counts as a dirty working tree for `--final` (N5); schema 0.2 started in N1 rather than N6 (N1); window and door counts per band (N6); the façade-line question beside Q40 (N6).

### v0.2 progress log

- N1 (27 Nov 2026): roof and floor slabs separated (B1), `roof_slabs` per storey, clear height under inclined elements at most medium, holes below 0.01 m² or 5 mm ignored (B3); fixtures `S5_roof_slabs` and `S5_roof_slabs_roofparts`; schema 0.2 and version 0.2.0 started (Q51); `docs/definition-changes.md` started with B1 and B3. Questions Q38 (decided again), Q39 (closed), Q49 to Q52.
- N2 (27 Nov 2026): floor plate from several slabs (B2): joints at 0.05 m, wall gaps at 0.60 m with 80 % wall cover, no bridge across external walls; `slab.joined`; `outlines_other` with relation and evidence; walls of bridges in façade evidence; new confidence trigger; fixtures `S6_split_slabs`, `_noext`, `_nowall`. Questions Q53 to Q58.
- N3 (27 Nov 2026): sort keys on output precision then GlobalId (Q60); `compare --tolerance` (`tolerant.py`, exit code 4) and `tools/compare_result_sets.py`; causes of finding 5 written into the known limits (P08 plane count decided by segment pairs at the 0.1 degree and 10 mm limits; round-column fill ratio depends on tessellation); `.github/workflows/ci.yml` for Windows, Ubuntu and macOS with Python 3.11 and 3.12, not run (R11); wording on one machine and across systems. Questions Q59 to Q62.
- N4 (27 Nov 2026): declared `scope` and `scope_fixed_on` in every metadata file (`scope.py`); the evaluator rejects rows outside the scope, counts unmatched items inside it only, and derives the totals from the human's rows; total rows removed from templates, protocol and generator; `PRACTICE:` notes in RESULTS.md; `docs/authoring-brief.md`; `lynxtrace benchmark pack`. Questions Q63 to Q66.
- N5 (27 Nov 2026): P05 to P08 labelled development models in RESULTS.md, REPORT.md and README.md; held-out class `public_heldout` (git-ignored folder, templates P09 and P10, separate column and section in RESULTS.md); `benchmark run --final` with its guard (clean tree, tag `definitions-frozen`) and `results/HELDOUT_LOG.md`; `fetch_public_models.py --heldout` (hashes only); `benchmark/public_heldout/CANDIDATES.md` with five candidates from the allowed sources (STEP Tools has no further building; four whole-building samples and one IDS example in the buildingSMART community repository). Questions Q67 to Q70. Waiting for a human to pick two candidates.
- Held-out choice (27 Nov 2026): the project lead picked C1 (P09, sports hall, IFC4, Revit 2020) and C2 (P10, clinic architectural model, IFC2X3). Both fetched with `--heldout`; sizes match the listings; hashes pinned and recorded in `benchmark/public_heldout/SOURCES.md`. Not opened, extracted or viewed.
- N6 (27 Nov 2026): HTML report without the unit "1" after counts, roof slabs dashed and polygons that were not joined in grey with their relation; window and door counts per storey (`facade.existing_openings`, Q72) in the schema, report and RESULTS.md; IFC2X3 slab quantity names verified in the IFC2x3 TC1 documentation and cross-checked (Q13 closed; on P08 this lowers the slab-area confidence of storeys 3 to 6); a window or door listed on one segment at most (Q73, found on P08); `tools/before_after.py` and the before-and-after table in REPORT.md; definitions, definition changes, known limits, protocol, confidence, README and REPORT updated for v0.2; façade-line question recorded, not implemented (Q71); equal polygons recorded (Q74). Full benchmark run: 0 failing checks, 24 of 24 variants pass; public models 1.4 s to 14.3 s. Questions Q71 to Q74.
- N7 (27 Nov 2026): untyped slabs with a top surface inclined by more than 5 degrees over more than half of their area are inferred roof slabs (`SLAB_INFERRED_ROOF`, `"inferred": true`); floor slabs inclined by more than 1 degree are left out of the thickness, which is `null` when they could decide it (`SLAB_INCLINED`); fixture `S5_roof_slabs_untyped`; second measurer (`<ID>.second.csv`) compared row by row, with the human-to-human deviation beside the extractor's in RESULTS.md; windows and doors with no host-wall relationship attached by position within 0.3 m (`attached_by`), medium confidence. P05 to P07 unchanged; P08 now attaches 198 of 259 windows and 27 of 205 doors. Questions Q75 to Q78.
- "Done when" of addendum 2, checked on 28 Nov 2026 at commit 9882d08: (1) 534 tests pass, none skipped or marked to fail; (2) all 25 synthetic variants pass within the SPEC.md 9.1 tolerances, including `S5_roof_slabs_roofparts`, `S5_roof_slabs_untyped` and both S6 variants, with 0 failing checks on 31 synthetic models; (3) `lynxtrace benchmark pack` wrote 6 IFC files, 10 empty templates with their metadata and 3 documents, and no `.html`, `.3dm`, `.py`, result `.json` or `.second.csv`; (4) on the clean tree `lynxtrace benchmark run --final` refused ("the git tag definitions-frozen is missing", exit code 1), and neither `results/public_heldout/` nor `results/HELDOUT_LOG.md` exists, so no held-out model has been extracted; (5) REPORT.md states the definition changes, their date (27 November 2026) and that P05 to P08 are development models; (6) QUESTIONS.md records the choices as Q49 to Q78. Still for a human: set the tag `definitions-frozen`, have the architects measure, and run the CI workflow somewhere it can run.
