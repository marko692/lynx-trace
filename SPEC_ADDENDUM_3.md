# LYNX TRACE v0.2.1: addendum 3 to SPEC.md (external walls and the floor plate)

Apply this on top of SPEC.md and addenda 1 and 2. Where they differ, this addendum wins. Every hard rule of SPEC.md section 3 (R1 to R13) still applies. Do not open, extract or view P09 or P10, and do not set the tag `definitions-frozen`.

Start by adding milestones N8 and N9 (section C6) to PLAN.md.

## Why

An independent review on 28 November 2026 reran commit `ecb341e` on a second machine (Ubuntu, Python 3.12.16, the pinned packages): 534 tests pass, 31 of 31 fixtures regenerate byte-identical, the benchmark gives 0 failing checks and 25 of 25 variants, `benchmark pack` writes no extractor output, and `benchmark run --final` refuses without the tag. Addendum 2 is implemented as written.

The review also found that addendum 2 itself was inconsistent. Rule 4 of B2 says that external walls separate what is inside the envelope from what is outside. It was applied to wall gaps only. Slabs that meet at a joint, or that touch, are joined even where an external wall stands along the line where they meet.

Observations from the v0.2 results of 28 November (no ground truth exists):

| Model, storey | What v0.2 returns | What the model shows |
|---|---|---|
| P08, "02 tweede verdieping" | Six joints of 10 to 12 mm closed. Gross area 315.90 m² (235.59 before B2). 48 façade segments (20 before), with three slots. 20 clear heights `null` | Five slabs of 10.96 to 20.25 m² were joined to the plate. Every one of those joints lies within 0.5 m of walls with `IsExternal = TRUE` over its whole length. Nothing lies above those five slabs |
| P08, "03 derde verdieping" | 87 façade segments (26 before B1). No joint closed | Since B1 the floor slabs alone form an inner plate and a band that surrounds it. The two touch, so the outline runs around both |
| P07, "Level 2" | Two polygons of exactly 59.37 m². The sort order picks the outline (Q74) | A measuring architect who is told to "use the largest" cannot know which one that is |

The first row corrects the review of 27 November. Finding 3 of addendum 2 read those slabs as missing floor area. The walls show that they lie outside the envelope.

## C1. External walls separate slab elements, however they meet (Must; revises B2)

Build the floor plate from slab elements and the connections between them.

1. **Elements.** Each floor slab (B1) with its plan polygon.
2. **Connections.** Two floor slabs are connected when their plan polygons overlap or touch, or when a joint bridge or a wall-gap bridge that B2 keeps lies between them. The contact zone of a connection is the overlap, the strip where the two polygons touch, or the bridge.
3. **Cut at external walls.** A connection is cut when both of these hold:
   - at least half of the contact zone's area lies within `WALL_SEARCH_DIST` (0.5 m) of the footprints of walls with `IsExternal = TRUE` in the storey's band;
   - each of the two slabs has more than half of its plan area outside the footprints of those same walls grown by `EDGE_STRIP_MARGIN = 0.10` m. This keeps an edge strip that lies under an external wall in the plate.
4. **Floor plate.** The slabs that remain connected form groups. The floor plate is the group with the largest plan area, with the bridges between its slabs. `outline` and every value derived from it use that group.
5. **The others.** Each other group is listed in `outlines_other` with its relation. A group that a cut separated has the relation `"beyond an external wall"` and the GlobalIds of the walls as evidence.

Details:

- A wall with no `IsExternal` property never cuts. The existing `SLAB_JOINED_UNKNOWN_WALL` rule for wall-gap bridges stays.
- A single slab element that runs from inside to outside (a balcony cast with the floor) stays whole. Say so in `docs/known-limits.md`.
- `slab.joined` gains `cut_at_external_walls`: the number of cut connections, with the wall GlobalIds. A `SLAB_BEYOND_EXTERNAL_WALL` warning lists the slabs left out and their areas.
- B2's rules for which bridges are kept do not change, except that rule 4 is now this rule and applies to every kind of connection.

If an equivalent method is simpler or more robust in Shapely, use it, keep the five outcomes above, and record the choice in QUESTIONS.md.

## C2. Floor plates of comparable size (Must; closes Q74)

- When another group has at least 90 % of the floor plate's area, write a `PLATE_NOT_UNIQUE` warning that names both, and give the outline and every value derived from it the `ambiguous` trigger (low).
- State the tie rule in plain words in `docs/definitions.md` and in the protocol: of groups whose areas are equal to 0.01 m², the plate is the one whose centroid has the smaller x, then the smaller y. Check that the code does exactly this.

## C3. The protocol must be usable without the software (Must)

Rewrite the floor-plate sentences of `docs/ground-truth-protocol.md` so that an architect can apply them in a viewer:

- The floor plate is the storey's floor slabs taken together. Stair landings and roof slabs are left out.
- Joints between slabs, and internal walls that stand between slabs, do not divide the plate.
- A floor slab that meets the rest only along an external wall is left out: a balcony, a porch or a terrace slab outside that wall. A wall is external when its `IsExternal` property says so. If the property is missing, the wall does not divide the plate.
- If the floor still falls into separate pieces, use the largest. If two are equal, use the tie rule of C2.
- Where the architect would draw the plate differently in practice, the note starts with `PRACTICE:`.

## C4. Record the second cross-platform comparison (Must)

Write into `REPORT.md` and `docs/known-limits.md`, dated 28 November 2026 and marked as measured before this addendum:

- Windows results as committed at `ecb341e` against a rerun on Ubuntu, compared with `tools/compare_result_sets.py`.
- Synthetic: 31 files, 0 differences. P05: 0. P06: 0.
- P07: 1 difference, the vertex count of one ring in `outlines_other`.
- P08: 38 differences. Façade planes 144 against 143. Open façade total length 423.645 against 423.658 m. One storey outline differs by 6.7 mm (Hausdorff). Two segment lengths differ by 6 mm. Azimuths differ by up to 0.32 degrees. Vertex counts of ten roof-slab outlines differ. `HOLE_IGNORED` 1 against 2.
- The result files differ byte for byte between machines only because the metadata holds the Python version (3.12.10 against 3.12.16).

Find the cause of the P08 differences that exceed 1 mm, or say that it is not known. Do not widen a tolerance.

## C5. Fixtures, documents and results (Must)

- New variants of `S6_split_slabs`, with analytical ground truth from the generator's own parameters (R7):
  - `balcony`: a separate FLOOR slab, 4.0 by 1.5 m, that touches the plate's edge outside a wall with `IsExternal = TRUE`. It stays out.
  - `terrace`: a FLOOR slab beyond a 10 mm joint that runs along an external wall. It stays out.
  - `edgestrip`: an edge strip 0.3 m wide under an external wall, joined by a 10 mm joint. It stays in.
  - `twoplates`: two equal plates separated by an external wall. The tie rule decides, with the warning of C2.
- The existing S5 and S6 fixtures must pass unchanged.
- `docs/definition-changes.md`: one entry for C1 and one for C2, dated the day this addendum is handed over, with the evidence above and the models affected.
- Update `docs/definitions.md`, `docs/known-limits.md`, README.md and REPORT.md. The before-and-after table in REPORT.md gets a third column for this version, for every value of P05 to P08 that changes.
- Leave two changes made by hand on 28 November as they are: the Install section of README.md, rewritten for Windows 11 Command Prompt and Python 3.12, and the 1-based `storey` input of the Grasshopper reader (Q79). If they are still uncommitted when you start, commit them first, as a commit of their own.
- Package version 0.2.1. Keep schema 0.2 if the new fields are additions only.
- Rule R8 as it applies here: this addendum gives no target value for any real model. Success is measured on the synthetic fixtures. For P05 to P08 you report what changed.

## C6. Milestones

- N8: C1 and C2 with the four new variants.
- N9: C3, C4 and C5, full benchmark run, documents.

One commit per milestone. Tests come with the code.

## Done when

1. Every earlier test and every new test passes, with none skipped.
2. All synthetic variants, including the four new ones, pass within the SPEC.md 9.1 tolerances.
3. REPORT.md shows the three versions side by side for P05 to P08 and states that this change, too, was made after inspecting their output.
4. No held-out model has been opened or extracted, and the tag `definitions-frozen` does not exist.
5. QUESTIONS.md records every choice this addendum left open.
