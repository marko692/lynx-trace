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
