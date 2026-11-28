# Definition changes

Every change to a definition is recorded here with its date, reason, evidence and the models it affects. After a human sets the git tag `definitions-frozen`, no definition changes without an entry here, and every affected result is relabelled (addendum 2, B7).

## 27 November 2026 (addendum 2, before `definitions-frozen`; no ground truth existed)

These changes were made after inspecting extractor output on P05 to P08. Those four models are therefore development models, not an untouched test set.

### B1. Floor slabs and roof slabs

- **Before:** every IfcSlab of a storey except LANDING entered the storey's slab values (Q12, decided on 26 November to keep).
- **After:** only floor slabs enter them. Roof slabs (typed ROOF, or parts of an IfcRoof) are listed under `roof_slabs`, still set Z_top and the top floor-to-floor, and still count as the slab above. A storey with only roof slabs has `null` slab values and does not count in `storey_count`. A clear height under an inclined element is at most medium confidence.
- **Reason:** a pitched roof inside an attic storey made that storey's outline, area and "thickness" describe the roof, not the floor plate, and blanked its clear heights. Blind measurement by the same definition could not have revealed this.
- **Evidence:** P05 storey 2 reported 13.000 by 11.000 m, 143.00 m², thickness 3.406 m and four `null` clear heights; the model holds one FLOOR slab of 11.8 by 9.8 m, 0.2 m thick, and two ROOF slabs spanning 13 by 11 m. P06 "Dachgeschoss" holds 21 ROOF slabs and P08 storey 5 holds 44.
- **Affects:** P05, P06, P08 (storeys holding roof slabs); synthetic fixtures S5_roof_slabs and its variants (new). No earlier synthetic fixture holds a roof slab.

### B3. Holes too small to be openings

- **Before:** every interior ring of the floor plate counted as a hole.
- **After:** rings below 0.01 m² or narrower than 5 mm are filled into the net area, not counted, and listed in a `HOLE_IGNORED` warning.
- **Reason:** gaps between slabs can leave slivers that are not openings (Q39).
- **Evidence:** P07 "Level 1" reported one hole of 0.00 m², a sliver 56 mm long and 0.43 mm wide.
- **Affects:** P07, and any model whose slabs leave slivers; synthetic fixture S6_split_slabs (N2).

### B2. One floor plate from several slabs

- **Before:** the storey outline was the largest polygon of the plain union of its slabs; the others were listed as bare rings.
- **After:** joints up to 0.05 m are closed; gaps up to 0.60 m are closed where walls cover at least 80 % of them and external walls make up at most half; the largest polygon is the floor plate. `slab.joined` reports the bridges; `outlines_other` items say why each polygon was not joined.
- **Reason:** precast joints and slabs modelled room by room left the outline covering only part of a storey.
- **Evidence:** P07 "Level 1": ten FLOOR slabs in four polygons of 64.91, 64.78, 25.42 and 25.42 m², 0.417 to 0.492 m apart; the outline covered one of the two dwellings. P08 "02 tweede verdieping": ten polygons with gaps of 0.010, 0.069 to 0.082 and 0.19 to 0.20 m, adding up to 338 m² against an outline of 235.59 m².
- **Thresholds:** 0.05 m, 0.60 m and 80 % are conventions, set after looking at P07 and P08.
- **Affects:** P07, P08 and any model whose floor slabs do not touch; synthetic fixtures S6_split_slabs and its two variants (new). The earlier synthetic fixtures are unchanged: their slabs touch or overlap.

### Measured effect of B1 to B3 on P05 to P08

REPORT.md section 2 lists every value of P05 to P08 that changed between the results of 26 November 2026 (v0.1 with addendum 1) and those of 27 November 2026 (v0.2), made with `tools/before_after.py`. In short: **B1** took the roof slabs out of the floor plates of the P05 and P06 attic storeys and of P08 storeys 3 (18 roof slabs) and 5 (44 roof slabs), and left P07 "Roof" with only roof slabs, so its slab values are `null` and `storey_count` fell from 3 to 2. **B2** closed joints only, on P08 storeys 4 (six joints, the widest 0.012 m; the plate grew from 235.59 to 315.90 m² gross) and 6 (one joint of 0.044 m); no wall-gap bridge was made on any public model. On P07 "Level 1" the gaps between the two dwellings stay open, because the walls in them are marked IsExternal TRUE. **B3** filled one sliver each on P07 "Level 1" and P08 storey 2. One change in the table is not caused by B1 to B3: P07 "Level 2" has two polygons of exactly 59.37 m² (the two dwellings), and the stable sort of N3 (Q60) now picks the other one as the outline (9 vertices instead of 8, opening area 125.16 instead of 124.97 m²). Which dwelling is "the largest polygon" is a tie that the definition does not settle (Q74).

## 27 November 2026 (addendum 2, N6; before `definitions-frozen`; no ground truth existed)

### IFC2X3 slab quantities are cross-checked (Q13)

- **Before:** IFC2X3 slabs had no quantity cross-check, so their slab values were at most medium confidence.
- **After:** `NominalWidth`, `GrossArea` and `NetArea` in any IfcElementQuantity of the slab are cross-checked as for IFC4. A value changes only in confidence, never in size (R2).
- **Reason:** addendum 2, B8 asked to verify the IFC2X3 names; the IFC2x3 TC1 page for IfcSlab could be read on 27 November 2026.
- **Evidence:** the page's "Quantity Use Definition" (Q13).
- **Affects:** P08: 16 slabs carry the quantities and disagree with their geometry by 6 % to 100 %, so the slab areas of storeys 3 to 6 are now low confidence. P07 has no such quantities. Synthetic fixtures: none carry IFC2X3 quantities; a test adds them.

### A window or door is listed on one segment only (Q73)

- **Before:** a window or door was listed on every segment that its host wall supports and whose span contains its centre.
- **After:** it is listed only on the segment whose line is nearest to its centre.
- **Reason:** found on the P08 results during N6: five windows were listed twice.
- **Evidence:** P08 storey 5 ("03 derde verdieping"): two parallel segments 0.114 m apart on either side of a slot in the floor plate, at y = 15.5 m and 15.614 m, both supported by the same wall.
- **Affects:** P08 storey 5 (10 listings become 5); the per-storey counts (B8, Q72) are unchanged. No synthetic fixture has such a slot.

## 27 November 2026 (addendum 2, N7: the Shoulds; before `definitions-frozen`; no ground truth existed)

### Roof slabs inferred from an inclined top surface (B1 Should, Q75)

- **Before:** a slab with no type was always a floor slab.
- **After:** a slab with no type or NOTDEFINED, not part of an IfcRoof, whose top surface is inclined by more than 5 degrees over more than half of its plan area is a roof slab (`"inferred": true`, `SLAB_INFERRED_ROOF`, medium confidence for the storey's slab values).
- **Reason:** the addendum's Should; exporters do not always type roof slabs.
- **Evidence:** synthetic fixture `S5_roof_slabs_untyped` (new): the two pitched slabs of S5 with no type give the same values as S5.
- **Affects:** none of P05 to P08 (no warning on 27 November 2026).

### No thickness from an inclined floor slab (B1 Should, Q76)

- **Before:** every floor slab's vertical extent entered the thickness statistic.
- **After:** a floor slab whose top surface is inclined by more than 1 degree over more than half of its plan area is left out (`SLAB_INCLINED`); the storey's thickness is `null` when the result would depend on it.
- **Reason:** a vertical extent is not a thickness.
- **Evidence:** tests that retype the S5 roof slabs as FLOOR.
- **Affects:** none of P05 to P08 (no warning on 27 November 2026).

### Windows and doors without a host wall attached by position (B8 Should, Q78)

- **Before:** a window or door was attached only through its host-wall relationship.
- **After:** one with no host-wall relationship at all is attached when its centre lies within 0.3 m of the segment's line, at medium confidence, with `attached_by: "geometry"`.
- **Reason:** the addendum's Should; P08 has 390 windows and doors without the relationship.
- **Evidence:** a test that removes the relationships from S1: all three openings are attached again at the same positions.
- **Affects:** P08 (198 of 259 windows and 27 of 205 doors attached, against 5 and 0 after N6). P05 to P07 are unchanged: every window and door there has a host-wall relationship.

## 28 November 2026 (addendum 3; before `definitions-frozen`; no ground truth existed)

These changes, too, were made after inspecting extractor output on P05 to P08.

### C1. External walls separate slab elements, however they meet (revises B2)

- **Before:** external walls kept slabs apart only across wall gaps (B2, rule 4: no wall-gap bridge where external walls made up more than half of the covered area). Slabs that touched, overlapped or met at a joint were joined whatever stood along the line where they met.
- **After:** the floor plate is built from slab elements and their connections (overlap, touch of at least 0.02 m, joint or wall-gap bridge). A connection is cut when at least half of its contact zone lies within 0.5 m of walls with IsExternal TRUE and both slabs lie mostly outside those walls grown by 0.10 m; the connected groups are built with the B2 joining; the largest group is the floor plate. `slab.joined.cut_at_external_walls` and `SLAB_BEYOND_EXTERNAL_WALL` report the cuts. Slabs lying one over the other are never cut (Q88).
- **Reason:** addendum 2 itself was inconsistent: rule 4 of B2 said external walls separate inside from outside, but it was applied to wall gaps only (finding of the independent review of 28 November 2026).
- **Evidence:** P08 "02 tweede verdieping": six joints of 10 to 12 mm joined five slabs of 10.96 to 20.25 m² to the plate (gross 315.90 m² against 235.59 before B2); every one of those joints lies within 0.5 m of walls with IsExternal TRUE over its whole length, and nothing lies above those slabs. P08 "03 derde verdieping": since B1 the floor slabs form an inner plate and a band that touch, so the outline ran around both (87 segments).
- **Affects:** P08 (storeys 3 to 6, see REPORT.md section 2); P07 (no value changes; cut counts and warnings only). P05 and P06 unchanged. Synthetic: new variants `S6_split_slabs_balcony`, `_terrace`, `_edgestrip`; the earlier fixtures' values are unchanged.

### C2. Floor plates of comparable size (closes Q74)

- **Before:** the largest polygon was the outline; equal areas were ordered by areas rounded to 0.01 m², then by centroid, and no warning was given.
- **After:** groups whose areas are equal to 0.01 m² are equal, and the one whose centroid has the smaller x, then y, is the floor plate; another group with at least 90 % of the plate's area gives `PLATE_NOT_UNIQUE` and low confidence for the outline and the values derived from it.
- **Reason:** a measuring architect told to "use the largest" cannot know which of two equal floors that is.
- **Evidence:** P07 "Level 2": two polygons of exactly 59.37 m²; the sort order picked the outline (Q74).
- **Affects:** P07 "Level 1" and "Level 2" (confidence only; the same outlines are chosen). Synthetic: new variant `S6_split_slabs_twoplates`.

### Vertices rounded to 0.1 micrometre (C4 follow-up, Q90)

- **Before:** vertices from the geometry engine were used at full precision.
- **After:** they are rounded to 7 decimals of a metre before any other step.
- **Reason:** coordinates exactly half-way between two points of the 0.5 mm snap grid were rounded either way by last-bit differences between systems, which explained the P08 differences above 1 mm in the second cross-platform comparison (`docs/known-limits.md`).
- **Evidence:** `tools/perturb_check.py` on P08: 71 to 125 differences under 1e-12 m of vertex noise before, none after.
- **Affects:** P08 ("04 dak": two segment lengths by up to 27 mm, and the façade planes there; roof-slab vertex counts) and P06 (roof-slab vertex counts). P05, P07 and the synthetic fixtures unchanged.
