# LYNX TRACE v0.2: addendum 2 to SPEC.md (floor plates, test method, cross-platform)

Apply this on top of SPEC.md and SPEC_ADDENDUM_1.md. Where they differ, this addendum wins. Every hard rule of SPEC.md section 3 (R1 to R13) still applies.

Start by adding milestones N1 to N6 (section B10) to PLAN.md. Then work through them in order.

## Why

An independent review on 27 November 2026 reran the repository on a second machine (Ubuntu, Python 3.12.16, the pinned packages). The result: 410 tests pass, 25 of 25 fixtures regenerate byte-identical, and the benchmark reproduces with 0 failing checks. The code does what its definitions say.

Two definitions give values that a façade designer cannot use on real models, and the test method has gaps that would weaken the evidence. No human ground truth exists yet, so this is the last moment to change a definition without tuning to the answers.

Findings, all from the committed results of 26 November:

| # | Model | What the result says | What the model contains |
|---|---|---|---|
| 1 | P05 FZK-Haus, storey 2 | Slab 13.000 by 11.000 m, 143.00 m², thickness 3.406 m; 8 façade planes; open façade total length 92.000 m; all four clear heights `null` | One FLOOR slab of 11.8 by 9.8 m, 0.2 m thick, and two slabs typed ROOF that together span 13 by 11 m and rise from Z 2.911 to 6.318 m (the pitched roof with its overhang). |
| 2 | P07 Duplex, storey "Level 1" | Outline 64.91 m², three other polygons | Ten FLOOR slabs forming four polygons of 64.91, 64.78, 25.42 and 25.42 m², 0.417 to 0.492 m apart (the slabs stop at walls). The outline covers one of the two dwellings. |
| 3 | P08 Schependomlaan, storey "02 tweede verdieping" | Outline 235.59 m², nine other polygons | Ten polygons with gaps of 0.010 m, 0.069 to 0.082 m and 0.19 to 0.20 m between neighbours. Their areas add up to 338 m². |
| 4 | P07, "Level 1" | 1 hole of 0.00 m² | A sliver 56 mm long and 0.43 mm wide (Q39). |
| 5 | Windows against Linux | 25 of 29 result files identical | S3: column `fill_ratio` 0.785263 against 0.784012. P06: two columns swap places in a list. P07: `outlines_other` in a different order. P08: 113 against 112 façade planes, open façade total length 335.728 against 335.741 m, one column `lean` 0.0 against 0.01. |
| 6 | P08 | 4, 43, 62, 20, 26 and 20 façade segments on its six storeys | The ground-truth protocol asks an architect to measure every one of them by hand. |

Findings 1 to 4 come from inspecting extractor output on P05 to P08. Those four models therefore stop being an untouched test set (section B7).

## B1. Floor slabs and roof slabs (Must; replaces the Q38 decision of 26 November)

A **roof slab** is an IfcSlab whose predefined type is ROOF, or that is a part of an IfcRoof (IfcRelAggregates). A **floor slab** is any other IfcSlab except LANDING.

- Storey slab values (`outline`, `area`, `gross_area`, `length`, `width`, `thickness`, `holes`), façade segments, façade planes and the building footprint use floor slabs only.
- Roof slabs still set `Z_top` for the building height and the top storey's floor-to-floor height, and still count as "the slab above" for the clear height (Q41 is unchanged).
- A storey that contains only roof slabs returns `null` slab values with the reason "the storey contains only roof slabs" and does not count in `building.storey_count`.
- Each storey lists the roof slabs it contains under `roof_slabs` (GlobalIds and plan outline), so nothing disappears silently.
- Where the element above a sample point is inclined by more than 1 degree, the clear height keeps its value, its confidence is at most medium and the method text says that the height holds at the sample points only.

Should, after N1 to N6 pass:

- An IfcSlab with no type or NOTDEFINED whose top surface is inclined by more than 5 degrees over more than half of its plan area is treated as a roof slab, with medium confidence and a `SLAB_INFERRED_ROOF` warning.
- A floor slab whose top surface is inclined by more than 1 degree returns `thickness: null` with a reason. A vertical extent is not a thickness.

Record in QUESTIONS.md that Q38 is decided again, by the project lead, on the date this addendum is handed over. Reason: the ground-truth protocol asks the architect to measure by the same definition, so blind measurement cannot reveal a definition that is wrong in practice, and a change made after ground truth exists would look like tuning.

## B2. One floor plate from several slabs (Must)

A storey's floor slabs often do not touch: precast elements have joints, and slabs modelled room by room stop at the walls. Join them by evidence, in this order.

1. **Union.** As now: the union of the plan projections of the storey's floor slabs. Call its polygons the parts.
2. **Joints.** Parts closer than `SLAB_JOINT_MAX = 0.05` m are joined. Compute the closing of the union at that distance (buffer out by half, then in by half, mitre joins). Of the area this adds, keep only the pieces that touch two or more different parts. Call a kept piece a bridge. A piece that touches a single part is a notch or slot of that part and is discarded, so no single slab changes shape.
3. **Wall gaps.** Repeat with `SLAB_WALL_GAP_MAX = 0.60` m. Keep a bridge only if wall footprints cover at least `WALL_BRIDGE_MIN_COVER = 0.80` of its area. Use every IfcWall and IfcCurtainWall whose vertical extent overlaps the storey's band (slab top to slab top plus floor-to-floor), whatever its IsExternal value and whatever storey contains it.
4. **External walls separate.** Do not keep a bridge if walls with `IsExternal = TRUE` make up more than half of its covered area. Slabs on the two sides of an external wall are inside and outside the envelope.
5. **Floor plate.** The largest polygon after joining is the storey's floor plate. `outline` and every value derived from it use the floor plate.

Output and evidence:

- `slab.joined`: the number of bridges of each kind, the largest gap closed, and the GlobalIds of the walls that justified wall-gap bridges.
- `outlines_other` becomes a list of objects: `ring`, `area`, `relation` (`"beyond an external wall"`, `"gap wider than 0.60 m"` or `"gap not covered by a wall"`) and `evidence`.
- A façade segment that runs along a bridge lists both slabs, and the wall where there is one, in its evidence.
- Confidence: joints do not lower it, and the method text states how many were closed. A wall-gap bridge sets a new trigger `slabs_joined_across_wall` (medium). A wall-gap bridge whose walls have no IsExternal property sets `ambiguous` (low) with a `SLAB_JOINED_UNKNOWN_WALL` warning.

The three thresholds are conventions (construction joints; walls up to a thick party wall), set after looking at P07 and P08. State that in `docs/definitions.md`.

If an equivalent method is simpler or more robust in Shapely, use it, keep the five outcomes above, and record the choice in QUESTIONS.md.

## B3. Holes too small to be openings (Must; closes Q39)

Ignore an interior ring whose area is below `HOLE_MIN_AREA = 0.01` m² or that is narrower than `HOLE_MIN_WIDTH = 0.005` m (it vanishes under an inward buffer of half that width). Ignored rings are filled into the net area, are not counted in `holes`, and are listed in a `HOLE_IGNORED` warning with their size.

## B4. Same result on every operating system (Must)

The call screens proposals for cross-platform compatibility, so this needs evidence.

- **Stable order.** Every list of elements is sorted by a key that uses coordinates rounded to the output precision (3 decimals) and ends in the GlobalId. `outlines_other` is sorted by area rounded to 0.01 m², then by rounded centroid. Rounding to 6 decimals, as in `columns.py`, lets floating-point noise decide the order.
- **Tolerant comparison.** Add `lynxtrace compare A.json B.json --tolerance`. It matches list items by GlobalId where one exists and by position otherwise, ignores list order, and reports every difference above 1 mm, 0.01 degrees or 0.01 m² and every difference in a count, label or `null`. Exit code 0 means none found.
- **Explain finding 5.** Find the cause of the S3 `fill_ratio` difference and of the P08 plane-count difference and write them into `docs/known-limits.md`. If a threshold decides a grouping on noisy geometry, say so. Do not widen a tolerance to hide it.
- **Continuous integration.** Add `.github/workflows/ci.yml`: Windows, Ubuntu and macOS runners with Python 3.11 and 3.12. Each run executes the tests, regenerates the fixtures and checks them byte for byte, and runs the synthetic benchmark. A final job compares the result sets of the three systems with `compare --tolerance` and stores the report as an artefact. The workflow never fetches public or held-out models. Rule R11 stands: write the file, do not push. A human publishes the repository.
- **Wording.** README, REPORT and `docs/known-limits.md` may say "byte-identical on repeated runs on one machine" (checked by `--deterministic`). Across operating systems they state only what the comparison measured, with the date.

## B5. Ground truth that an architect can finish (Must)

- **Declared scope.** Add `scope` and `scope_fixed_on` to every `<ID>.meta.json`. The scope lists what is measured: building values, storey values, columns, the storeys whose façade segments are measured, the façade planes, and the storey and façade for existing openings. The evaluator reads the scope, rejects rows outside it, counts unmatched extractor items only inside it, and takes every completeness denominator from it. RESULTS.md prints the scope of each model. Today the evaluator infers scope from which rows exist; make it explicit.
- **Default scopes, fixed by rule and not by looking at output.** Authored models: everything. Public and held-out models: all building and storey values, all columns, the façade segments and opening heights of two storeys (the ground storey, which is the one with the main entrance, and the highest storey that has a floor slab; the architect names both in the metadata before measuring), the façade planes that contain those segments, and existing openings on one façade of the lower of the two storeys.
- **No derived rows.** Remove `facade.total_length`, `facade.total_opening_area`, `building.open_facade.total_length` and `building.open_facade.total_area` from the templates and the protocol. The evaluator sums the architect's own rows when the scope covers every segment involved, and otherwise reports the total as "not evaluated".
- **Practice notes.** The protocol asks the architect to start a note with `PRACTICE:` wherever the defined value is not the value they would hand to a façade designer. RESULTS.md lists these under "Definition notes from the measuring architects". They are not failures.
- **Second measurer (Should).** Accept `<ID>.second.csv`. Where it exists, RESULTS.md reports the deviation between the two humans beside the deviation between extractor and human.
- **Authoring brief.** Write `docs/authoring-brief.md` for the architects who model A01 to A04: model as you would for a client, with your tool's default IFC export and without simplifying anything for the extractor. Record the tool, version, export setting and model view in the metadata. Ask for a frame building (slabs, columns, cores) in A02 and A04, a roof modelled the way the tool does it by default in A03, and one balcony or terrace slab in A03 or A04. Whoever models a building does not measure it.

## B6. Architect pack (Must)

Add `lynxtrace benchmark pack --out DIR`. It writes a folder holding the IFC files, the empty templates with their metadata files, `ground-truth-protocol.md`, `authoring-brief.md`, `definitions.md` and a list of SHA-256 hashes. It contains no result, no report, no `.3dm` file and no extractor code. The architects receive this folder and nothing else until they hand in. State this in the protocol and in REPORT.md.

## B7. Development models and held-out models (Must)

- Label P05 to P08 as **development models** in RESULTS.md, REPORT.md and README.md, with one sentence: definitions B1 to B3 were revised on 27 November 2026 after inspecting extractor output on these models, before any ground truth existed.
- Add `benchmark/public_heldout/` (git-ignored like `benchmark/public/`), IDs P09 and P10.
- Propose at least four candidates in `benchmark/public_heldout/CANDIDATES.md`: source address, licence statement, authoring tool, building type and file size. Look first in the sources SPEC.md 9.3 already allows. Ask before contacting any other host (R11). Prefer a non-residential frame building, and a file exported by a tool other than ArchiCAD 18 or 20 and Revit Architecture 2011, which are the only tools seen so far. A human picks two from the descriptions.
- Fetch the two files and record their hashes. Do not open, extract or view them.
- `lynxtrace benchmark run` skips held-out models. `lynxtrace benchmark run --final` includes them. It refuses to run if the working tree is dirty or the tag `definitions-frozen` is missing, and it appends the date, the commit and the file hashes to `results/HELDOUT_LOG.md`. Each held-out model gets one first run. Later runs are logged as repeats.
- A human sets the tag `definitions-frozen` after N1 to N6 are reviewed. From then on, a change to a definition needs an entry in `docs/definition-changes.md` and relabels every affected result.

## B8. Report and reader (Must)

- The HTML report prints the unit `1` after dimensionless values ("2 1", "[0.766, 0.643] 1"). Print no unit there.
- The plan drawing shows `outlines_other` in grey and roof slabs as a dashed outline, each with its relation, so a reader sees what was left out and why.
- Each storey table shows how many windows and how many doors the file contains in that storey's band, and how many of each were attached to a façade segment. On 26 November the extractor attached 1 of the 38 windows and doors in P07 and 0 of the 464 in P08 (both counts include interior doors). Measure again after B2. Put the numbers into RESULTS.md and `docs/known-limits.md`.
- Should: where the host-wall relationship is missing, attach a window or door by geometry (centre within 0.3 m of the segment's line and inside the storey band), with medium confidence.
- Verify the IFC2X3 base-quantity names against the documentation (Q13, R12).

## B9. Fixtures, schema and documents (Must)

- New synthetic fixtures with analytical ground truth from the generator's own parameters (R7):
  - `S5_roof_slabs`: two storeys; the upper storey contains one FLOOR slab and two pitched slabs typed ROOF with an overhang. Variants: the roof as parts of an IfcRoof; the roof slabs with no type (for the Should in B1).
  - `S6_split_slabs`: one storey built from precast strips with 10 mm joints; a second zone beyond a 0.2 m internal wall; a porch slab beyond a 0.3 m wall with `IsExternal = TRUE`; a 30 mm notch in a single slab that must stay; a 50 by 50 mm hole that is ignored and a 1.0 by 1.0 m shaft that is kept. Variants: the walls without IsExternal; a 0.3 m gap with no wall.
- Schema `lynxtrace-0.2.schema.json`; keep the 0.1 schema. Package version 0.2.0.
- `docs/definition-changes.md`: one entry per changed definition with date, reason, evidence and the models it affects. Start with B1 to B3.
- Update `docs/definitions.md`, `docs/known-limits.md`, `docs/ground-truth-protocol.md`, README.md and REPORT.md. REPORT.md gets a before-and-after table for every value on P05 to P08 that B1 to B3 changed.
- Record one more open question beside Q40, and do not implement it: a floor slab that stops inside the walls (P05 storey 2 lies 0.1 m inside the storey below) forms its own façade planes, because planes follow the slab edge. Whether the façade line is the slab edge or the outer face of the supporting wall is for the AMALTEA mentor to confirm in month 1. Add it to `docs/known-limits.md`.
- Rule R8 as it applies here: this addendum gives no target value for any real model. The numbers in "Why" are observations. Success is measured on the synthetic fixtures. For real models you report what changed.

## B10. Milestones

- N1: B1 and B3 with `S5_roof_slabs`.
- N2: B2 with `S6_split_slabs`.
- N3: B4.
- N4: B5 and B6.
- N5: B7 (candidates, guard, log; fetching waits for the human's choice).
- N6: B8 and B9, full benchmark run, documents.

One commit per milestone. Tests come with the code.

## Done when

1. Every earlier test and every new test passes, with none skipped.
2. All synthetic variants, including S5 and S6, pass within the SPEC.md 9.1 tolerances.
3. `lynxtrace benchmark pack` produces a folder that contains no extractor output.
4. `lynxtrace benchmark run --final` refuses to run without the tag, and no held-out model has been extracted.
5. REPORT.md states the definition changes, their date, and that P05 to P08 are development models.
6. QUESTIONS.md records every choice this addendum left open.
