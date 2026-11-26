# LYNX TRACE proof of concept v0.1: build specification for Claude Code

You are building a proof of concept for Lynxcraft d.o.o. Read this whole file before you write any code. Then write `PLAN.md` and start with milestone M0.

## 1. What this is and why it matters

LYNX TRACE reads an IFC building model and returns the building parameters that a parametric façade model needs. Every value is computed from the model's geometry and carries the GlobalIds of the IFC elements it came from.

The measured results of this proof of concept will be quoted in a grant application (AMALTEA open call, Challenge 1, "IFC extraction to inform parametric façade design modelling"). Evaluators check what applicants claim, and they include computational-design experts who know Rhino and Grasshopper well. A wrong or inflated number can get the application rejected.

So the order of priorities is fixed:

1. Correct and honest results.
2. Clear failure reporting.
3. Feature count, last.

## 2. Scope

### Must

1. A Python package `lynxtrace` with a command-line interface.
2. A JSON output format with a JSON Schema.
3. A Grasshopper reader (script and wiring guide) and a `.3dm` exporter.
4. A benchmark harness: synthetic fixture generator, public-model fetcher, ground-truth templates, evaluation script, results tables.
5. Documentation: README, definitions, confidence rules, ground-truth protocol, Grasshopper guide, final REPORT.

### Should (only after every Must passes)

6. A static HTML plan report per model: one file, inline SVG, no server.

### Will not build

No web application, API or server. No LLM or other AI calls. No editing or writing of IFC files. No fallback editor for reference points. No curtain-wall panel detail. No mapping to any third-party design tool. No database, authentication, Docker or hosted CI. These belong to the funded project. Building them now would make the application's nine-month plan untrue.

## 3. Hard rules

- **R1. Deterministic.** The same input file gives the same output. No randomness, no network, no AI at run time.
- **R2. Geometry first.** Compute every dimension from element geometry. Use property sets and quantity sets only as a cross-check.
- **R3. Never guess.** A value that cannot be computed is returned as `null` with a `reason`. Never return 0 or a silent default. The one permitted default is true north (see 7.6), and it is flagged.
- **R4. Evidence on every value.** Each non-null value lists at least one GlobalId that resolves in the source file.
- **R5. Separate the three classes of test model.** Synthetic, authored and public models are stored, evaluated and reported separately. Never merge them into one headline number.
- **R6. You do not produce ground truth for real models.** For authored and public models you create empty templates only. A human architect measures those values without seeing the extractor's output. Never fill them in, and never derive them from the extractor.
- **R7. Independent ground truth for synthetic models.** The fixture generator writes ground truth from its own input parameters. It must not import or call any extractor code.
- **R8. No tuning to the answers.** Extractor code never reads a ground-truth file.
- **R9. No hidden failures.** Do not skip, xfail or delete a test to get a green run. A case that fails stays visible in `results/FAILURES.md` with its cause.
- **R10. Honest documents.** README and REPORT state only what the evaluation script measured. No accuracy claim about real models until human ground truth exists.
- **R11. Stay inside the repository.** Do not push, create a remote, publish a package or open a pull request. Ask before installing system packages or contacting any host other than PyPI and the three model sources in 9.3.
- **R12. Check the documentation.** The IfcOpenShell API changed between 0.7 and 0.8. Before using a function, check the documentation for the installed version at docs.ifcopenshell.org. Do not rely on memory. The same holds for Rhino 8 scripting (developer.rhino3d.com).
- **R13. Record open questions.** If a definition here is ambiguous, apply the conservative reading, record the question and your choice in `QUESTIONS.md`, and continue.

## 4. Environment and layout

- Python 3.11 or 3.12. Must run on Windows, macOS and Linux.
- Dependencies: `ifcopenshell`, `shapely`, `numpy`, `jsonschema`, `pytest`, `rhino3dm`. Pin exact versions in `pyproject.toml`.
- Licence: Apache-2.0. Copyright "Lynxcraft d.o.o., 2026".
- Prose in British English. Identifiers in ASCII (`facade`, not `façade`).
- Initialise a git repository on branch `main`. Commit at the end of each milestone with tests passing.

```
pyproject.toml  LICENSE  README.md  CLAUDE.md  PLAN.md  QUESTIONS.md  REPORT.md
src/lynxtrace/        cli, io, units, storeys, geometry, slabs, facades, columns,
                      orientation, geolocation, evidence, confidence, output, evaluate, report
schema/lynxtrace-0.1.schema.json
grasshopper/          core.py (pure Python), lynxtrace_reader.py (component script)
tools/                make_fixtures.py, fetch_public_models.py, export_3dm.py
benchmark/synthetic/  generated IFC files, committed
benchmark/authored/   empty, with a README: architects add A01 to A04 here
benchmark/public/     git-ignored IFC files; SOURCES.md is committed
benchmark/ground_truth/{synthetic,authored,public}/
results/              generated JSON, RESULTS.md, FAILURES.md
tests/
docs/                 definitions.md, confidence.md, ground-truth-protocol.md,
                      grasshopper.md, usability-test.md, known-limits.md
```

Write `CLAUDE.md` in M0. It holds the hard rules of section 3, so later sessions keep them.

## 5. Command line

```
lynxtrace extract MODEL.ifc --out result.json [--deterministic] [--3dm out.3dm] [--report out.html]
lynxtrace validate result.json
lynxtrace compare a.json b.json
lynxtrace evaluate --results results/ --ground-truth benchmark/ground_truth/ --out results/RESULTS.md
lynxtrace benchmark run
```

- `--deterministic` leaves out timestamps and timings, so two runs give byte-identical files.
- `compare` reports the differences between two results for the same building, for example the same design exported from two authoring tools.
- `benchmark run` extracts every model under `benchmark/` and then evaluates.
- Exit codes: 0 success, 1 usage error, 2 unreadable or not an IFC file, 3 unsupported schema. Bad input never produces a traceback. Catch it, log it and exit with the code.
- Supported schemas: IFC2X3 and IFC4. Read IFC4X3 on a best-effort basis and add a warning.

## 6. Output format

One JSON document per model. The tree form below is canonical. Write the JSON Schema (draft 2020-12) and validate every output against it in the tests.

```json
{
  "schema": "lynxtrace/0.1",
  "source": {"file": "S2.ifc", "sha256": "...", "bytes": 0, "ifc_schema": "IFC4", "application": "..."},
  "project": {"true_north": {}},
  "site": {"latitude": {}, "longitude": {}, "elevation": {}, "map_conversion": {}},
  "building": {"height": {}, "storey_count": {}, "footprint": {"length": {}, "width": {}, "rotation": {}}},
  "storeys": [
    {"name": "...", "global_id": "...",
     "elevation": {}, "floor_to_floor": {},
     "slab": {"outline": {}, "area": {}, "gross_area": {}, "length": {}, "width": {}, "thickness": {}, "holes": {}},
     "facade_segments": [
       {"start": [0.0, 0.0], "end": [24.0, 0.0], "length": 24.0, "height": 3.3, "azimuth": 180.0,
        "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, -1.0, 0.0]},
        "wall_coverage": 1.0, "offset_slab_to_wall": 0.0,
        "method": "...", "evidence": ["..."], "confidence": "high"}
     ],
     "columns": [
       {"position": [6.0, 0.3], "base_z": 0.0, "top_z": 3.3, "section": [0.4, 0.4], "shape": "rectangular",
        "method": "...", "evidence": ["..."], "confidence": "high"}
     ]}
  ],
  "log": {}
}
```

Every scalar leaf shown as `{}` is a value object:

```json
{"value": 13.2, "unit": "m", "method": "top of roof slab minus top of lowest floor slab",
 "evidence": ["<GlobalId>", "<GlobalId>"], "confidence": "high"}
```

A value that could not be computed:

```json
{"value": null, "reason": "IfcSite has no RefLatitude", "evidence": ["<GlobalId of IfcSite>"]}
```

- Units: metres, square metres, decimal degrees. Round on output only: 0.001 m, 0.01 m², 0.01 degrees, 7 decimals for latitude and longitude. Keep full precision internally.
- Coordinates are in the IFC project coordinate system, Z up.
- `log` holds the lynxtrace and IfcOpenShell versions, element counts per class, timings per stage, a timestamp, and a list of structured warnings (`code`, `message`, `global_ids`).
- `application` comes from the file header and from IfcApplication.

## 7. Parameter definitions

Write these into `docs/definitions.md`. The human ground-truth protocol uses the same definitions.

Shared tolerances, kept as named constants in one module:

| Constant | Value |
|---|---|
| Coordinate snap before any 2D union | 0.0005 m |
| Collinear merge, angle | 0.1 degrees |
| Collinear merge, distance | 0.001 m |
| Minimum façade segment | 0.02 m |
| Wall search distance from a façade segment | 0.5 m |

Geometry comes from IfcOpenShell with world coordinates. Check in the documentation which length unit the geometry engine returns, and prove it with a fixture modelled in millimetres. Attribute values such as storey elevations are in project units and need the unit scale.

### 7.1 Storeys

- Storeys are the IfcBuildingStorey entities, sorted by elevation.
- `elevation` is the Elevation attribute converted to metres. If it is missing, use the Z of the storey's placement and lower the confidence to medium.
- `floor_to_floor` is the next storey's elevation minus this one. For the top storey it is the top of the highest roof or slab minus this storey's elevation, and the method text says so.
- Elements belong to the storey that contains them (spatial containment). An element with no container is assigned by its base Z to the nearest storey at or below it within 0.5 m, with a warning.

### 7.2 Building height

- `building.height` = Z_top minus Z_base.
- Z_top is the highest Z of the geometry of all IfcSlab and IfcRoof elements.
- Z_base is the top Z of the lowest IfcSlab of type FLOOR or BASESLAB.
- Evidence: the element that sets Z_top and the element that sets Z_base.
- `building.storey_count` is the number of storeys that contain at least one slab.

### 7.3 Slab dimensions, per storey

- Take every IfcSlab contained in the storey, except type LANDING. If the type is missing or NOTDEFINED, include the slab and set confidence to medium.
- Project each slab's mesh onto the plan, unite the triangles, then unite the slabs. Snap coordinates before the union.
- `outline` is the exterior ring of the largest resulting polygon, counter-clockwise, with collinear vertices merged. List other polygons under `outlines_other`.
- `gross_area` is the area inside the exterior ring. `area` subtracts the holes. `holes` gives their count and total area.
- `length` and `width` are the long and short sides of the minimum rotated rectangle of the outline.
- `thickness` is the vertical extent of each slab's mesh. Report the area-weighted most common value. If slabs differ by more than 5 mm, add a warning that lists them.
- Cross-check thickness and area against the slab's quantity set when one exists. Look up the exact quantity names in the buildingSMART specification for each schema. A disagreement above 10 mm or 1% lowers confidence to low and adds a warning.
- A storey without slabs returns `null` values with a reason.

### 7.4 Façade segments, per storey

The façade line of v0.1 is the slab edge. Curtain walls hang in front of the slab edge, so this is the line a façade designer starts from.

- The segments are the edges of the storey's slab outline, in counter-clockwise order.
- Each segment has `start`, `end`, `length`, `height`, `azimuth` and `plane`.
- `height` is the storey's `floor_to_floor`.
- `azimuth` is the direction of the outward normal, clockwise from true north, in the range 0 to 360. With an edge direction `d` on a counter-clockwise ring, the outward normal is `(d.y, -d.x)`.
- Cross-check against walls: IfcWall elements whose Pset_WallCommon.IsExternal is true, and all IfcCurtainWall elements. Project their footprints. A wall supports a segment when it lies within the search distance of the segment's line and overlaps at least half of its span.
- `wall_coverage` is the share of the segment's length that supporting walls cover. `offset_slab_to_wall` is the median distance from the slab edge to the outer wall face. Add the walls' GlobalIds to the evidence.
- `building.footprint.length` and `.width` come from the minimum rotated rectangle of the union of all storey outlines. `rotation` is the azimuth of the long axis, in the range 0 to 180.

### 7.5 Columns, per storey

- Take every IfcColumn.
- `position` is the centroid of the column's plan footprint. `base_z` and `top_z` are its vertical extent.
- `section` gives the two sides of the footprint's minimum rotated rectangle, larger first. `shape` is `rectangular` when the footprint fills at least 98% of that rectangle, `circular` when it fills between 74% and 80% (a tessellated circle fills slightly less than pi/4), and `other` otherwise. The label is informative only.
- If the line from the centroid of the bottom footprint to the centroid of the top footprint leans more than 1 degree from vertical, mark the column `inclined` and report both points.
- Proxy rule: an IfcBuildingElementProxy or IfcMember is reported as a column when it is at least 2.0 m high, its height is at least four times its largest plan dimension, its footprint is at most 1.5 m², and it leans less than 1 degree. Such a column has confidence medium and the method text names the rule.
- A column that spans several storeys is reported once, at its containing storey, with `spans_storeys` set.

### 7.6 Orientation

- True north is the TrueNorth direction of the main 3D geometric representation context, not of a sub-context.
- `project.true_north.value` is the unit vector `[x, y]` in project coordinates.
- The azimuth of any plan direction `d` is `(atan2(d.x, d.y) - atan2(n.x, n.y))` in degrees, modulo 360, where `n` is true north.
- If TrueNorth is absent, the IFC specification's default applies: the project's positive Y axis. Return it with `"assumed": true` and confidence low.
- Evidence: the GlobalId of the IfcProject, plus a `path` string to the attribute, because the context itself has no GlobalId.

### 7.7 Geolocation

- `site.latitude` and `site.longitude` come from IfcSite RefLatitude and RefLongitude. These are compound angles: degrees, minutes, seconds and millionths of a second, all with the same sign. Convert to decimal degrees.
- `site.elevation` is RefElevation in metres.
- A missing value, or exactly 0 and 0 for both angles, returns `null` with a reason.
- `site.map_conversion` reports eastings, northings, height, rotation, scale and the CRS name when the file has them. Check how IFC4 and IFC2X3 files carry this, and whether IfcOpenShell has a helper for it.
- Grid north from a map conversion is not true north. Report both and never mix them.

## 8. Evidence and confidence

- Every GlobalId in an evidence list must resolve in the source file. Test this.
- Confidence has three levels with fixed triggers. Write them into `docs/confidence.md`.
  - **high**: computed from geometry of elements with the expected IFC class, and any available cross-check agrees.
  - **medium**: computed, but a class or type was inferred by rule, an attribute was missing and replaced from geometry, or no cross-check was available where one is defined.
  - **low**: an assumption was used, a cross-check disagrees, or the geometry had to be repaired.

## 9. Benchmark

### 9.1 Synthetic fixtures (class S)

`tools/make_fixtures.py` builds IFC files with the IfcOpenShell authoring API and writes their ground truth analytically from its own parameters (rule R7).

| Base | Building |
|---|---|
| S1 | Single storey, rectangle 12.0 by 8.0 m, external walls |
| S2 | Four storeys, rectangle 24.0 by 12.0 m, floor to floor 3.3 m, column grid at 6.0 m, curtain walls |
| S3 | Five storeys, L-shaped plan, columns |
| S4 | Six storeys, plan with two non-orthogonal façade planes at 12 and 25 degrees, columns |

Variants, applied to S2 and where meaningful to S4:

| Variant | Change |
|---|---|
| mm | Project length unit is millimetres |
| ifc2x3 | Written as IFC2X3 |
| north30 | True north rotated by 30 degrees |
| rot17 | Whole building rotated by 17 degrees and moved to large coordinates such as 462000, 101000 |
| split | Each slab made of two or three pieces |
| proxy | Columns written as IfcBuildingElementProxy |
| noext | No IsExternal property on walls |
| nogeo | No latitude and longitude on the site |
| noelev | Storey Elevation attribute empty |
| untyped | Slab type NOTDEFINED |

Synthetic tolerances: lengths and positions within 1 mm, angles within 0.01 degrees, areas within 0.01 m².

Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models. Print this sentence at the top of `results/RESULTS.md`.

### 9.2 Authored models (class A)

A human adds these later. Architects will model four buildings in real authoring tools and export them: A01 single-storey rectangle, A02 multi-storey rectangle with a column grid exported from two tools, A03 L-shaped multi-storey, A04 multi-storey with non-orthogonal façade planes.

Create `benchmark/authored/README.md` with the naming convention, and an empty ground-truth template for each. Do nothing else for this class.

### 9.3 Public models (class P)

`tools/fetch_public_models.py` downloads four models into `benchmark/public/`, which is git-ignored.

| ID | Model | Where to start looking |
|---|---|---|
| P05 | KIT FZK-Haus, `AC20-FZK-Haus.ifc`, IFC4 | https://downloads.steptools.com/docs/stpfiles/ifc/ |
| P06 | KIT Institute, `AC20-Institute-Var-2.ifc`, IFC4 | the same page |
| P07 | Duplex Apartment, architecture model, IFC2X3 | https://www.wbdg.org/node/9165 |
| P08 | Schependomlaan design model, IFC2X3 | https://github.com/openBIMstandards/DataSetSchependomlaan |

- Find the working download link for each file yourself. Record URL, date, SHA-256 and the licence statement, or "no licence stated", in `benchmark/public/SOURCES.md`.
- Do not commit these files. If a download fails, stop and report. Do not substitute another model.
- Create empty ground-truth templates. Humans fill them in (rule R6).

### 9.4 Ground-truth files

One CSV per building, with a small metadata file beside it (measured by, date, tool, SHA-256 of the IFC file).

```
parameter,storey,x1,y1,x2,y2,value,unit,note
building.height,,,,,,13.200,m,
slab.area,1,,,,,288.000,m2,
facade.segment,1,0.000,0.000,24.000,0.000,24.000,m,
column,1,6.000,0.300,,,,m,
site.latitude,,,,,,46.0569000,deg,
```

- Façade segments and columns carry plan coordinates, so the evaluator can match them to results by position. A human measuring blind cannot know the extractor's numbering.
- Write `docs/ground-truth-protocol.md` for the architects: the definitions of section 7 in plain words, how to read each value in an authoring tool or IFC viewer, and the rule that they must not look at extractor output first.

## 10. Evaluation

`lynxtrace evaluate` produces `results/RESULTS.md`, a CSV of the same data, and `results/FAILURES.md`. These six KPIs are the ones the call names.

| KPI | Measure |
|---|---|
| Dimensional deviation | Absolute difference in mm for lengths and positions, in degrees for angles. Median, 95th percentile and maximum per building |
| Completeness | Non-null results divided by ground-truth rows. Where no ground truth exists yet, report non-null required values divided by required values and label it "self-declared" |
| Traceability | Non-null values with at least one resolving GlobalId, divided by non-null values |
| Processing time | Wall-clock seconds from command start to JSON written. Median of three runs. Record platform, CPU, memory and Python version |
| Usability without programming | Not automatable. Write `docs/usability-test.md`: the task, a timer sheet and an observer's notes form |
| Tolerance of modelling conventions | Each synthetic variant against its base ground truth: pass or fail with the cause. For authored pairs, the output of `compare` |

- Match façade segments by midpoint and columns by position, nearest first, within 0.5 m. Unmatched items on either side count as failures.
- Where ground truth is missing, print "not yet measured". Do not leave the cell blank and do not estimate.
- RESULTS.md has separate sections for classes S, A and P, each with its own totals.

## 11. Grasshopper reader

You cannot run Rhino. Design for that.

- `grasshopper/core.py` is pure Python with no Rhino imports. It turns a result document into plain lists: outline points per storey, façade rectangles, panel rectangles for a given module width, column points and a north arrow. Unit-test it.
- `grasshopper/lynxtrace_reader.py` is the script for a Rhino 8 Grasshopper Python 3 script component. Keep it under 80 lines. It only converts the lists from `core.py` into Rhino geometry.
- Inputs: `json_text` or `path`, `module` (panel width in metres), `storey` (index, or -1 for all), `reload`.
- Outputs: `outlines`, `facades`, `panels`, `columns`, `north`, `info`.
- Changing `module` must regenerate the panels. Changing the JSON file must regenerate everything. Find in the McNeel documentation how a Grasshopper definition re-reads a changed file, and describe it.
- `docs/grasshopper.md` gives exact wiring steps for a person who has never used Grasshopper, and a checklist of what they should see for S2.
- `tools/export_3dm.py` writes the same geometry to a `.3dm` file with `rhino3dm`, on named layers. It lets a person check results in Rhino without Grasshopper.
- State plainly in REPORT.md that the component script is untested inside Rhino and that a human must test it.

## 12. Tests

- Unit tests for the geometry helpers.
- Every synthetic fixture meets the synthetic tolerances.
- Invariance: rotation, translation, units and true-north variants give the same dimensions as their base.
- Determinism: two runs with `--deterministic` are byte-identical.
- Every output validates against the schema.
- Every evidence GlobalId resolves.
- Bad input (empty file, text file, truncated IFC) gives the right exit code and no traceback.
- No network access at import or run time. Enforce it in the tests.

## 13. Milestones

| Milestone | Content |
|---|---|
| M0 | PLAN.md, CLAUDE.md, environment check, documentation read, repository skeleton |
| M1 | Fixture generator with analytical ground truth for S1 and S2, JSON Schema, output skeleton |
| M2 | Units, storeys, building height, orientation, geolocation |
| M3 | Slabs and façade segments. Fixtures S3 and S4 and all variants |
| M4 | Columns and the proxy rule |
| M5 | Evaluate, compare and benchmark run. Public models fetched and extracted |
| M6 | Grasshopper reader, `.3dm` export, documents |
| M7 | Should: static HTML plan report |
| M8 | Hardening, README, REPORT.md |

Commit at the end of each milestone. Update PLAN.md as you go.

## 14. Done means

- All tests pass with nothing skipped.
- `lynxtrace benchmark run` completes on a clean checkout after the fixtures and public models are in place.
- `results/RESULTS.md` shows class S complete, and classes A and P as "not yet measured" for deviation.
- `REPORT.md` contains: what was built; the results tables by class; every failure with its cause; every definition or assumption that needs a human decision; what a human still has to do (authored models, blind ground truth, the Rhino test, the usability test); and the exact commands to reproduce everything.
- README says what the tool is, what it is not, how to run it, and shows the results table that the evaluation script generated.

## 15. Start

1. Read this file again and list anything unclear in `QUESTIONS.md`.
2. Check the environment and the documentation named in R12.
3. Write `PLAN.md` with the milestones and the risks you see.
4. Begin M0.
