# Open questions and the choices made

Rule R13: where the specification is ambiguous, the conservative reading is applied, the question is recorded here, and work continues. Every item needs a human decision before the results are quoted. Items are numbered so that code comments and documents can refer to them (for example "see Q7").

Status: **open** = a human should confirm the choice. **closed** = settled by documentation or by a test.

## Environment and repository

**Q1. Where does the repository live?** (open)
The specification assumes its own repository. The working folder `C:\Users\hozja\Lynxcraft` holds unrelated company files and is not a git repository.
Choice: the proof of concept lives in its own folder `C:\Users\hozja\Lynxcraft\lynx-trace`, with its own git repository on branch `main`. Nothing outside that folder is changed.

**Q2. Which IfcOpenShell version?** (closed)
R12 mentions the 0.7 to 0.8 change. PyPI now serves 0.9.0.post1.
Choice: pin 0.9.0.post1. Its documentation (docs.ifcopenshell.org, built for 0.9.0post1) and the installed docstrings were checked. `ifcopenshell.api.run` is deprecated in this version; the direct call style is used.

**Q3. Platforms.** (open)
The specification asks for Windows, macOS and Linux. Only Windows 11 with Python 3.12 is available here.
Choice: code avoids platform-specific paths and calls. Tests ran on Windows only. REPORT.md says so.

## Units and geometry

**Q4. Snapping and precision.** (open)
Section 7 asks for a 0.0005 m coordinate snap before any 2D union. Snapping a rotated or non-orthogonal outline to a 0.5 mm grid moves each vertex by up to 0.25 mm per axis. On a 24 m by 12 m slab that changes the area by up to about 0.02 m², which is more than the 0.01 m² synthetic tolerance, and it tilts a 1 m edge by up to 0.03 degrees.
Choice: snap before every union, as specified, so that the union is topologically robust. After the union, each output vertex is replaced by the original (unsnapped) vertex nearest to it, if one lies within the snap distance. Vertices created by the union itself (intersections) keep their snapped position. This keeps full precision internally, as section 6 asks.

**Q5. Unit of the geometry engine.** (closed)
Checked in the 0.9 documentation ("Internally IfcOpenShell uses meters", `convert-back-units` default false) and proven by a probe: a slab in a millimetre project returns vertices in metres. A test on the `S2_mm` fixture keeps this proven.

## Storeys and height

**Q6. Unassigned elements, "nearest storey at or below it within 0.5 m".** (open)
Reading A: candidate storeys have an elevation at most 0.5 m above the element's base Z; the highest candidate wins. Reading B: the nearest storey below the base Z, and only if it is within 0.5 m.
Choice: reading A. Under reading B a floor slab whose top is at storey level (so its base is one slab thickness below) would never be assigned. If no storey qualifies, the element is left unassigned with a warning and appears only in building-level values.

**Q7. Elements contained in a space, building or site.** (open)
Choice: an element contained in an IfcSpace is assigned to the storey above that space in the spatial tree. An element that is a part of an aggregate (for example a slab inside an IfcRoof) takes the container of the aggregate. An element contained directly in an IfcBuilding or IfcSite has no storey container and is assigned by base Z (Q6), with a warning.

**Q8. Z_base when no slab is typed FLOOR or BASESLAB.** (open)
Section 7.2 takes Z_base from the lowest slab of type FLOOR or BASESLAB. In the `untyped` variant every slab is NOTDEFINED.
Choice: if no FLOOR or BASESLAB slab exists, use the lowest slab whose type is missing or NOTDEFINED, lower the confidence to medium, and say so in the method text. This mirrors the rule of section 7.3. Slabs typed ROOF, LANDING or anything else never set Z_base.

**Q9. "Lowest" slab for Z_base.** (open)
Choice: the eligible slab with the lowest top Z. Z_base is that top Z.

**Q10. Which elements set Z_top.** (open)
Choice: every IfcSlab of any type, every IfcRoof with its own body geometry, and the parts of every IfcRoof (parts are usually IfcSlab ROOF). Z_top is the highest vertex Z of their meshes.

**Q11. `storey_count`.** (open)
"Storeys that contain at least one slab." Choice: slabs that enter the section 7.3 slab union, so a storey holding only a LANDING slab is not counted.

**Q12. Roof slabs hosted on a floor storey.** (replaced by addendum 2, B1, on 27 Nov 2026)
Section 7.3 takes every IfcSlab in the storey except LANDING. A roof slab contained in the top floor storey is therefore merged into that storey's outline and thickness statistics.
Choice: follow the specification literally. The synthetic fixtures model roofs as IfcRoof elements, so they do not exercise this case; real models may. Listed in `docs/known-limits.md`.

## Slabs

**Q13. Which quantity names are cross-checked.** (closed on 27 Nov 2026: see the Q13 update of N6)
Section 7.3 asks for the buildingSMART names. To be looked up per schema in M3 and recorded here.

**Q14. Per-slab cross-check against storey values.** (open)
Quantity sets describe one slab; `area` and `thickness` describe the storey union.
Choice: the cross-check runs per slab: the slab's own projected area against its quantity, and its own mesh thickness against its quantity. A disagreement on any slab lowers the storey value's confidence to low and adds a warning that names the slab.

**Q15. Thickness tie-break.** (open)
"Area-weighted most common value." Choice: group slab thicknesses that agree within 0.001 m, sum the plan area per group, pick the group with the largest area; on an exact tie, the thinner value. Deterministic.

## Façades

**Q16. "Overlaps at least half of its span".** (open)
Choice: "its" is the wall's span. A wall supports a segment when (a) every vertex of its plan footprint lies within 0.5 m of the segment's infinite line, and (b) at least half of the wall's projected length on that line falls inside the segment. Condition (a) keeps perpendicular walls of the neighbouring façade out without an extra angle tolerance. Reading "its" as the segment's span would mean no short wall could ever support a long segment.

**Q17. Walls with no IsExternal property.** (open)
Section 7.4 uses walls whose `Pset_WallCommon.IsExternal` is true. R2 says geometry comes first.
Choice: walls with IsExternal true are used with high confidence. Walls with IsExternal explicitly false are never used. Walls with no IsExternal value are used only if they meet the geometric support test of Q16; the segment's confidence drops to medium and a warning names them. The `noext` variant measures this.

**Q18. Sign and statistic of `offset_slab_to_wall`.** (open)
Choice: signed distance along the outward normal from the slab edge to the outer face of each supporting wall; positive means the wall face is outside the slab edge (a curtain wall hung in front). The outer face position is the largest signed distance of the wall footprint's vertices. The value is the median over supporting walls. With no supporting wall the value is `null` with a reason, and `wall_coverage` is 0.0 (a measured zero, with a reason in the method text).

**Q19. Façade plane origin and segment order.** (open)
Choice: `plane.origin` is the segment start at the storey's elevation. Segments start at the outline vertex with the lowest Y, then the lowest X, and run counter-clockwise. The evaluation matches by midpoint, so the order does not affect results.

**Q20. Curtain walls without their own geometry.** (open)
Real exporters often give IfcCurtainWall no body and put the geometry on its parts (IfcPlate, IfcMember). Choice: if an IfcCurtainWall has no body geometry, its footprint is the union of its parts' footprints, and the parts' GlobalIds are added to the evidence.

**Q21. Footprint rotation for a square or near-square.** (open)
`rotation` is the azimuth of the long axis of a minimum rotated rectangle. If the two sides differ by less than 0.001 m, the axis is ambiguous. Choice: report the rotation of the first rectangle edge in shapely's output, set confidence low, and add a warning.

## Columns

**Q22. Curtain wall mullions and the proxy rule.** (open)
Vertical mullions (IfcMember) meet every condition of the proxy rule and would be reported as columns.
Choice: an IfcMember is not considered for the proxy rule if its predefined type is MULLION or PLATE, or if it is a part of an IfcCurtainWall. A warning counts how many were excluded.

**Q23. Section of an inclined column.** (open)
The plan footprint of an inclined column is stretched by the lean. Choice: for an inclined column, `section` comes from the bottom footprint, and the method text says so. `position` stays the centroid of the plan footprint as specified, and both end points are reported.

**Q24. `spans_storeys`.** (open)
Choice: a list of the GlobalIds of every storey whose elevation lies at or above the column's base Z minus 0.01 m and below its top Z minus 0.01 m. The field is present only when the list has more than one storey.

## Orientation and geolocation

**Q25. Rotation of the `rot17` variant.** (open)
Choice: the building is rotated 17 degrees anticlockwise in plan about the project origin and then moved by (462000, 101000). The rotation and translation sit in the IfcSite placement, as many exporters write it. True north stays the project Y axis, so façade azimuths change by minus 17 degrees and the ground truth says so. All lengths, areas and heights must match the base.

**Q26. S4 geometry: "two non-orthogonal façade planes at 12 and 25 degrees".** (open)
Choice: one façade is rotated 12 degrees and another 25 degrees from the orthogonal grid of the rest of the plan. The exact vertices are written in `tools/make_fixtures.py` and in the ground-truth metadata.

**Q27. Units in value objects.** (open)
Choice: `m`, `m2`, `deg` and `1` (dimensionless, for counts and unit vectors). Unit vectors round to 7 decimals.

## Evaluation

**Q28. Processing time.** (open)
Choice: three separate runs of `lynxtrace extract` per model, each in its own process, timed from process start to the JSON file being written; the median is reported. Because three runs triple the time, `benchmark run` accepts `--runs` with default 3.

## Added during M1 and M2

**Q29. Façade segments shorter than 0.02 m.** (open)
Section 7 sets a minimum façade segment of 0.02 m but not what happens to a shorter edge.
Choice: the shortest such edge is collapsed to its midpoint, repeatedly, then collinear vertices are merged again. A warning counts the collapsed edges. Areas are taken from the union polygon before this step, so they are not changed by it.

**Q30. Collinear merge with two tolerances.** (open)
Section 7 gives 0.1 degrees and 0.001 m. Choice: a vertex is removed only when both hold: its turning angle is below 0.1 degrees and its distance from the line through its neighbours is below 1 mm. With "either", a 0.09 degree kink between two 20 m edges (17 mm out of line) would be removed.

**Q31. Storey Elevation attribute that disagrees with the storey placement.** (open)
The top storey's floor-to-floor mixes the Elevation attribute with geometry Z. If the attribute and the placement Z differ by more than 1 mm, the two frames may differ. Choice: report as specified, add a warning, and lower the top storey's floor-to-floor confidence to low (a cross-check disagrees).

**Q32. Mesher precision.** (open)
The IfcOpenShell default linear deflection (1 mm) lets a tessellated 0.5 m round column lose up to 2 mm of width. Choice: linear deflection 0.1 mm and angular deflection 0.1 rad, fixed in `geometry.py`. The `section` of a round column is still measured on the tessellated mesh, as specified.

**Q33. Which walls can support a storey's façade segment.** (open)
Section 7.4 does not say whether only walls of the same storey count. A curtain wall modelled once for several storeys is common. Choice: any candidate wall whose vertical extent overlaps the storey's band (elevation to elevation plus floor-to-floor) by more than 0.01 m, whatever storey contains it.

**Q34. Shape of `holes` and `map_conversion` in the output.** (open)
The canonical tree shows both as value objects. Choice: `holes.value` is `{"count": n, "area": a}` with unit m2. `map_conversion.value` is an object with `eastings`, `northings`, `orthogonal_height` (m), `rotation` (degrees, grid north), `scale`, `crs` and `source`. A field absent from the file stays null; no default is applied.

**Q13 update (M1).** IFC4 names checked in the buildingSMART property set templates shipped with IfcOpenShell (`Pset_IFC4_ADD2.ifc`): `Qto_SlabBaseQuantities` with `Width` ("Nominal width (or thickness) of the slab"), `GrossArea` and `NetArea`. IFC2X3 has no Qto_ templates in that file, and the buildingSMART IFC2x3 pages refused the request (HTTP 403). Choice until a human confirms the IFC2X3 names: no quantity cross-check for IFC2X3 files, so their slab values are at most medium ("no cross-check available").

## Added during M5

**Q35. P07 Duplex Apartment: the source page has gone.** (decided by the project lead on 26 Nov 2026: see the Q35 update)
The specification points to https://www.wbdg.org/node/9165. On 26 Nov 2026 that page returned "404 Page Not Found", and the WBDG site search found no Duplex files. The buildingSMART community repository (github.com/buildingsmart-community/Community-Sample-Test-Files, folder `IFC 2.3.0.1 (IFC 2x3)/Duplex Apartment`) holds `Duplex_A_20110907.ifc` and its README says the files were hosted by the US National Institute of Building Sciences from 2009 to 2020, were taken down, and are republished there under CC BY 4.0.
Choice: `tools/fetch_public_models.py` points to that copy, because it is the same file by name and stated history, not another model. A human should confirm this, or remove P07 from the script.

**Q36. P08 Schependomlaan: the repository has moved.** (closed by the source)
github.com/openBIMstandards/DataSetSchependomlaan now holds only a README: "Schependomlaan has moved!", pointing to the buildingSMART sample-files repository, whose README in turn moved user-contributed files to buildingsmart-community/Community-Sample-Test-Files. The design model is `Design model IFC/IFC Schependomlaan.ifc` there, stored with Git LFS. The dataset README grants use "for scientific and academic purposes".

**Q37. Public models not downloaded in this session.** (closed: see the Q37 update)
Running `tools/fetch_public_models.py` was refused by the permission check of the Claude Code session that built this proof of concept. No model was substituted. A human runs `python tools/fetch_public_models.py` and then `lynxtrace benchmark run`.

## Added after the public models were extracted (26 Nov 2026)

**Q35 update.** The project lead approved downloading P07 from the buildingSMART community copy on 26 Nov 2026. Evaluators should still be told that the WBDG page is gone and where the file came from.

**Q37 update.** (closed) After the project lead's approval in the chat, `tools/fetch_public_models.py` ran on 26 Nov 2026 and downloaded all four models. Their SHA-256 hashes are now pinned in the script.

**Q38. Sloped roof slabs in a floor storey.** (decided: see the two Q38 decisions below)
In P05 (FZK-Haus) the pitched roof is modelled as IfcSlab elements contained in the attic storey "Dachgeschoss". Definition 7.3 takes every non-LANDING slab of the storey, so the roof joins that storey's outline (143 m² instead of the 120 m² floor), and "thickness" (the vertical extent of each mesh) becomes 3.406 m. A SLAB_THICKNESS_VARIES warning flags it.
Choice: no change, because the specification is explicit and the ground truth has not been measured yet. Options for a human: exclude slabs typed ROOF from storey slab values (they still count for Z_top), and measure thickness perpendicular to the slab rather than vertically.

**Q39. Tiny holes from gaps between slabs.** (closed by addendum 2, B3)
In P07 (Duplex) one storey reports a hole whose area rounds to 0.00 m²: a sliver 56 mm long and 0.43 mm wide between two slabs. Snap rounding to the 0.5 mm grid did not close it, although it is narrower than the grid. Definition 7.3 counts every interior ring as a hole.
Choice: no change. Option for a human: ignore holes below an area or width threshold, which the specification does not give.

## Added for addendum 1 (façade openings and façade planes)

**Q40. "Total length and width of the open façade".** (open, to be confirmed with the AMALTEA mentor in month 1)
The call's "total length and width of the open façade" is read here as the length and height of each façade plane, together with the overall length and width of the building. This reading has to be confirmed with the AMALTEA mentor in month 1. (Addendum A6.)

**Q41. What counts as "the slab above" for the clear height.** (open)
Addendum A1 speaks of slabs. In many models, and in all synthetic fixtures, the top storey is covered by an IfcRoof, not an IfcSlab. Choice: the candidates above are every IfcSlab other than LANDING and every IfcRoof (and its parts), from any storey. LANDING slabs are left out, as in 7.3. With this, the top storey has a clear height up to the roof's underside instead of `null`.

**Q42. Clear height from three samples.** (open)
A1 samples the segment at its quarter points and midpoint, 0.25 m inside the outline. Choice: at each sample, the top of this storey's slab is the highest hit of this storey's slabs on a vertical line, and the underside above is the lowest bottom hit of a candidate (Q41) whose bottom lies more than 1 mm above that top. `clear_height` is the smallest (underside − top) over the samples. A sample outside the outline, or not on this storey's slab, is skipped. If some valid samples have nothing above, the others decide, with a warning and medium confidence; if none has anything above, `null` with a reason. `opening.slab_top` reports the top at the deciding sample.

**Q43. Totals with a missing value.** (open)
Choice: `facade.total_opening_area` of a storey and `building.open_facade.total_area` are `null`, with a reason, when any contributing value is `null`. A partial sum is never returned as a total.

**Q44. Façade plane grouping, length and area.** (open)
Choice: segments are taken storey by storey (lowest first) and in their order; a segment joins the first plane whose direction is within 0.1 degrees (same orientation, so façades facing opposite ways never share a plane) and whose line lies within 10 mm of both segment end points; otherwise it starts a new plane with its own start point and direction. `length` is the measure of the union of the members' intervals along the direction (gaps are not counted); `extent` gives the first and last point of that union. Plane `area` is the sum of the members' length times floor-to-floor, so set-back storeys count with their shorter length. `building.open_facade.total_area` is the sum of the plane areas (the gross façade area, floor to floor). An alternative would be the sum of the clear opening areas; that sum is reported per storey as `facade.total_opening_area`.

**Q45. Columns along a plane.** (open)
Choice: columns of the plane's member storeys whose plan position lies within 1.0 m of the plane's line (either side) and whose distance along the direction falls inside the plane's extent. Each column element is listed, so a grid repeated on four storeys appears four times. `bays` (Should) are the distances between consecutive distinct positions, where positions within 1 mm count as one.

**Q46. Index base of plane segment references.** (open)
Choice: `segments` entries give `storey_index` (the 1-based `index` of the storey, lowest first) and `segment_position` (the 0-based position in that storey's `facade_segments` list).

**Q47. The `setback` variant of S4.** (open)
Addendum A4 asks that the top two storeys are set back on one side. Choice: storeys 5 and 6 are set back 4 m on the west side. The south plane and the 25-degree north plane then have shorter segments on those storeys, and the west façade of storeys 5 and 6 forms its own plane. The strip left over on storey 4 is covered by a terrace modelled as an IfcRoof contained in storey 5, so storey 4 keeps a slab above (Q41).

**Q38 update (addendum 1).** The same choice also blanks clear heights: where roof slabs sit in a floor storey, they count as "this storey's slab", so nothing lies above them and `clear_height` is `null` with a reason (P05 attic storey: 4 of 4 segments; P08 storey 5, which holds 44 ROOF slabs: 26 of 26). Excluding ROOF slabs from a storey's slab values (while keeping them as "the slab above") would remove both effects. This needs a human decision; nothing was changed.

**Q48. Existing openings (A3, Should).** (open)
Choice: a window or door is listed on a segment only when its host wall, found through IfcRelFillsElement, IfcOpeningElement and IfcRelVoidsElement, is one of the segment's supporting walls; its centre along the segment lies within the segment; and its lowest point lies in the storey's band (slab top to slab top plus floor-to-floor). Windows without that relationship are not listed. `position` is the centre along the segment from its start; `start` and `end` its extent; `width` = end − start; `sill_height` = lowest point minus the slab top; `height` = vertical extent; all from the element's own geometry, which may include the frame. Confidence is medium when the host wall has no IsExternal property.

**Q38 decision (26 Nov 2026).** (closed by the project lead) Keep definition 7.3 as specified: roof slabs contained in a floor storey stay in that storey's slab values, including the vertical-extent thickness and the clear heights that become `null` above them. Revisit once blind ground truth for the public models exists.

## Added for addendum 2 (v0.2)

**Q38 decided again (27 Nov 2026, addendum 2 B1).** (closed by the project lead, on the date addendum 2 was handed over; this replaces the decision of 26 November)
Roof slabs (IfcSlab typed ROOF, or a part of an IfcRoof) are left out of storey slab values, façade segments, façade planes and the footprint. They still set Z_top and the top storey's floor-to-floor, and still count as the slab above (Q41). Each storey lists them under `roof_slabs`; a storey with only roof slabs returns `null` slab values and does not count in `storey_count`. Reason: the ground-truth protocol asks the architect to measure by the same definition, so blind measurement cannot reveal a definition that is wrong in practice, and a change made after ground truth exists would look like tuning.

**Q39 closed by addendum 2 B3.** An interior ring below 0.01 m², or narrower than 5 mm (it vanishes under an inward buffer of 2.5 mm), is not a hole: it is filled into the net area, not counted, and listed in a `HOLE_IGNORED` warning with its area and width.

**Q49. Which slabs are parts of an IfcRoof.** (open)
Choice: a slab is a roof part when any aggregate ancestor (IfcRelAggregates, followed upwards) is an IfcRoof, not only its direct parent.

**Q50. When the element above is "inclined".** (open)
Choice: at each valid sample, the face hit from below on the lowest element above gives the slope (angle of its normal from vertical). If any sample's element above is inclined by more than 1 degree, the clear height keeps its value, its confidence is at most medium, and the method text says that it holds at the sample points only.

**Q51. Schema 0.2 starts in N1.** (open)
Addendum 2 B9 places schema 0.2 and package version 0.2.0 in N6, but N1 already changes the output (`roof_slabs`). Choice: `lynxtrace-0.2.schema.json` and version 0.2.0 start in N1 and are completed in N6. The 0.1 schema file is kept; `validate` checks a document against the version it declares, and the Grasshopper reader accepts both.

**Q52. Fixture S5 geometry.** (open)
Choice: the attic floor slab lies 0.1 m inside the storey below (as in P05); the two roof slabs are 35-degree extrusions of their (y, z) cross-section along X, 0.25 m thick perpendicular to the roof, with a 0.5 m overhang. Their undersides are planes, so the clear heights under them are analytic. The roof-parts variant writes the same two slabs untyped as parts of an IfcRoof.

**Q53. The joining method in Shapely (B2).** (open)
Choice: the closing is `buffer(+r, join_style="mitre")` followed by `buffer(-r, join_style="mitre")`, with r half the threshold. The area it adds is the difference between the closed and the original union, both on the 0.5 mm snap grid, so floating-point slivers vanish. A piece touches a part when they are within 1e-6 m; pieces below 1e-8 m² are ignored. After joining, the original slab vertices are restored within the snap distance (Q4). This keeps the five outcomes of B2.

**Q54. The relation of a polygon that was not joined.** (open)
Choice: the rejected gaps between that polygon and the floor plate decide; if there are none, any rejected gap of that polygon decides. "beyond an external wall" wins over "gap not covered by a wall"; with no rejected gap the relation is "gap wider than 0.60 m". The item's `area` is the area inside its ring.

**Q55. Gap width of a bridge.** (open)
Choice: the diameter of the largest circle that fits inside the bridge (Shapely `maximum_inscribed_circle`). It equals the gap width for a straight gap and is a little larger where a joint bends.

**Q56. Walls for wall-gap bridges.** (open)
Choice: the storey's band is its elevation to elevation plus floor-to-floor. Wall cover is the area of the union of the wall footprints inside the bridge. An IfcCurtainWall takes IsExternal from `Pset_CurtainWallCommon`. "A wall-gap bridge whose walls have no IsExternal property" is read as: any covering wall without it, which makes the floor plate low confidence.

**Q57. What `slab.joined` counts and which slabs are evidence.** (open)
Choice: `joints` and `wall_gaps` count the bridges inside the floor plate; `largest_gap` is the widest of them (`null` with none); `walls` are the walls of its wall-gap bridges. The plate values list as evidence the slabs whose plan meets the floor plate; the other polygons list theirs. `thickness` is still taken from all floor slabs of the storey.

**Q58. Clear-height samples that fall into a joint.** (open)
A sample on a construction joint hits no slab and is skipped, like a sample over an opening. In fixture S6 the joints are placed off the quarter points of the segments so that every segment keeps samples. Listed in the known limits.

**Q59. What `compare --tolerance` matches and compares.** (open)
Choice: storeys, columns, roof slabs, existing openings and columns along a plane are matched by GlobalId; façade segments by midpoint, façade planes by the midpoint of their extent and other outlines by centroid (nearest first, within 0.5 m). Lengths and positions: 1 mm; areas: 0.01 m²; angles: 0.01 degrees; latitude and longitude: 1e-7 degrees; unit vectors: by angle. A wall coverage is compared as covered length (1 mm), a column fill ratio as an area difference over its section (0.01 m²). Counts, labels (confidence, shape, relation, class, inclined), nulls, evidence sets, element counts and warning codes must match exactly. Method and reason texts are not compared.

**Q60. Sort keys.** (open)
Choice: columns by rounded (y, x) then GlobalId; existing openings by rounded position then GlobalId; roof slabs by rounded lowest (y, x) then GlobalId; columns along a plane by rounded distance, storey index, GlobalId; polygons of a union and other outlines by area rounded to 0.01 m², then rounded centroid; storeys by rounded elevation, name, GlobalId; the outline starts at the vertex with the lowest rounded Y, then X.

**Q61. Exit code of `compare --tolerance`.** (open)
Choice: 4 when any difference is found, so that it cannot be mistaken for a usage error (1).

**Q62. The CI comparison.** (open)
Choice: Ubuntu is the reference; Windows and macOS are compared with it for each Python version. The comparison job fails when any difference is found, and its report is kept as an artefact either way.

**Q63. The scope format.** (open)
Choice: `scope` holds `building`, `storeys` and `columns` (true or false), `facade_segments` ("all", "none" or a list of storey numbers), `facade_planes` ("all", "none" or "containing measured segments") and `existing_openings` ("all", "none" or the storey and the façade as start and end point `[x1, y1, x2, y2]`). An opening row belongs to the declared façade when its centre lies within 0.5 m of that line. A scope with placeholders, or with an empty `scope_fixed_on`, is "not fixed yet" and the model is not evaluated. Synthetic metadata declares everything, fixed on 27 November 2026.

**Q64. What "rejects rows outside it" means.** (open)
Choice: such rows are listed in FAILURES.md under "Rows outside the declared scope (not evaluated)" and counted in the model's note in RESULTS.md; they are neither checks nor failures. Planes declared as "containing measured segments" are all accepted as rows; an unmatched extractor plane counts only if one of its segments lies on a scoped storey. Without a declared scope (as in the per-group unit tests) the scope is inferred from the rows, as in v0.1.

**Q65. Derived totals.** (open)
Choice: per storey in scope, `facade.total_length` is checked against the sum of the human's segment lengths and `facade.total_opening_area` against the sum of length times opening height (only if every segment has one); the building's open-façade length needs every plane in scope, its area every storey's segments in scope (sum of length times façade height). Tolerance: the single-value tolerance times the number of rows summed. Otherwise the total is listed as "not evaluated". The generator no longer writes total rows either, so synthetic totals are checked the same way.

**Q66. The architect pack.** (open)
Choice: `benchmark pack --out DIR` copies the IFC files of the authored, public and held-out classes, the templates whose metadata names nobody in `measured_by`, the protocol, the authoring brief and the definitions, writes a README and `SHA256SUMS.txt`, and refuses to write into a folder that is not empty or to include any `.html`, `.3dm`, `.py` or result `.json` file.

**Q67. How held-out models are reported.** (open)
Choice: held-out models are their own column and section in RESULTS.md ("Class P: public, held-out models"), beside the development models P05 to P08, and are never merged with them. Their results go to `results/public_heldout/`; their ground truth to `benchmark/ground_truth/public_heldout/`, with the same default scope as the other public models.

**Q68. What counts as a dirty working tree for `--final`.** (open)
Choice: any output of `git status --porcelain`, that is, modified, staged or untracked files that are not ignored. The tag is checked with `git rev-parse --verify refs/tags/definitions-frozen^{commit}`. The log records the date (UTC), the commit, the tag's commit, each held-out file's SHA-256 and "first" or "repeat" (a hash already in the log is a repeat).

**Q69. Describing and fetching held-out candidates without opening them.** (open)
Choice: candidate facts come only from listings and READMEs; file sizes from the GitHub file page, not from the file. `fetch_public_models.py --heldout` downloads the chosen files and records size and SHA-256 only, with no header check (the public-model fetch checks the IFC header; the held-out fetch does not). Searching the Open IFC Model Repository, the buildingSMART IFC examples or Trimble Connect needs a question first (R11).

**Q70. Held-out timings across runs.** (open)
Choice: a run without `--final` keeps the held-out models' timings from the last `--final` run in `results/timings.json`, so the processing-time KPI of that class is not lost.

**Q13 update (addendum 2, N6).** (closed) On 27 November 2026 the IFC2x3 TC1 page for IfcSlab (https://standards.buildingsmart.org/IFC/RELEASE/IFC2x3/TC1/HTML/ifcsharedbldgelements/lexical/ifcslab.htm) could be read. Its "Quantity Use Definition" lists NominalWidth ("Total nominal (or average) width (or thickness) of the slab"), Perimeter, GrossArea, NetArea, GrossVolume, NetVolume, GrossWeight and NetWeight, held in an IfcElementQuantity attached by IfcRelDefinesByProperties. It names no quantity set. Choice: for IFC2X3 files every IfcElementQuantity of a slab is searched for NominalWidth (thickness), GrossArea and NetArea, and the cross-check then works as for IFC4 (Q14). Tested on the `S2_ifc2x3` fixture with the quantities added by the test: agreeing values give high confidence, a thickness 0.1 m off gives low confidence and `QTO_THICKNESS_DISAGREES`. Effect on the public models: P07 (IFC2X3) has no slab quantities with these names and is unchanged. P08 (IFC2X3, ArchiCAD 18) has them on 16 slabs, and their areas differ from the slab geometry by 6 % to 100 % (for example 331.09 m² from geometry against 12.29 m² in the quantity set; two slabs have 0.00 m²), so 32 `QTO_AREA_DISAGREES` warnings are written and the slab areas of P08 storeys 3 to 6 are now low confidence instead of medium. No value changed: geometry decides, the quantities only cross-check (R2). Why ArchiCAD's GrossArea differs this much is not known; a human should look at one of these slabs.

**Q71. Façade line: slab edge or outer face of the supporting wall.** (open; not implemented, addendum 2, B9)
A floor slab that stops inside the walls forms its own façade planes, because planes follow the slab edge (P05: the attic floor slab lies 0.1 m inside the storey below, so its four segments start new planes; the synthetic `S5_roof_slabs` repeats this on purpose). Whether the façade line is the slab edge (as defined since v0.1, definition 7.4) or the outer face of the supporting wall is for the AMALTEA mentor to confirm in month 1, together with Q40. Choice until then: the slab edge, unchanged. `offset_slab_to_wall` already reports the distance between the two lines per segment.

**Q72. What the window and door counts per storey count.** (open)
Choice: `facade.existing_openings` of a storey counts every IfcWindow and IfcDoor whose lowest point lies in the storey's band (elevation − 0.01 m up to elevation + floor-to-floor − 0.01 m, the same band as A3), and how many of them are listed on one of the storey's façade segments. Interior doors count, as in the addendum's own figures (P07: 38, P08: 464 windows and doors in the file). An element without geometry is not counted. The counts are dimensionless and high confidence; their evidence is the storey and the attached elements. A storey without a band (no elevation or no floor-to-floor) gives `null` with a reason.

**Q73. A window that qualifies for two segments.** (open)
Found on P08 storey 5 during N6: the floor plate has a slot 0.114 m wide, so two parallel segments facing opposite ways lie within 0.5 m of the same wall, and five windows in that wall were listed on both segments. Choice: a window or door is listed only on the segment of its storey whose line is nearest to its centre (on a tie, the first segment in order). Each element therefore appears at most once per storey, and the per-storey counts (Q72), which counted each element once already, are unchanged.

**Q74. Two floor polygons of equal area.** (open)
Definition 7.3 takes the largest polygon as the outline. P07 "Level 2" has two polygons of exactly 59.37 m², the two mirrored dwellings of the duplex, kept apart because the walls between them are marked IsExternal TRUE (B2). The order of N3 (Q60: area rounded to 0.01 m², then rounded centroid, then GlobalId) decides which becomes the outline; since N3 it is the dwelling at x = 0.4 to 4.1 m, before it was the one at x = 4.7 to 8.4 m. Choice: keep the stable order and the definition; the other dwelling is listed in `outlines_other`. A human should decide whether equal polygons should give a warning or lower confidence.

**Q75. How "top surface inclined over more than half of its plan area" is measured.** (open; addendum 2, B1 Should)
Choice: a triangle of the slab's mesh belongs to the top surface when nothing of the same mesh lies above its centroid; it is inclined when its normal is more than the threshold from vertical (vertical faces have no plan area and do not count). The share is the plan area of the inclined top triangles (half the vertical component of their cross product) divided by the slab's plan area (the union of its projected triangles). This is independent of the triangles' winding. An untyped slab (no type, an empty type or NOTDEFINED; USERDEFINED is a type) that is not already a roof part becomes a roof slab when the share at 5 degrees exceeds one half: it is listed under `roof_slabs` with `"inferred": true`, a `SLAB_INFERRED_ROOF` warning names it, and the slab values of the storey that leaves it out are medium confidence. Consequence: a ramp modelled as an untyped IfcSlab steeper than 5 degrees is treated as a roof slab. On P05 to P08 no slab is inferred (27 November 2026).

**Q76. Which floor slabs have no thickness, and what the storey reports.** (open; addendum 2, B1 Should)
The addendum says that a floor slab whose top surface is inclined by more than 1 degree returns `thickness: null`. Choice: the same measure as Q75, at 1 degree and more than half of the plan area. Such slabs are left out of the thickness statistic (Q15) and named in a `SLAB_INCLINED` warning; their quantity-set thickness is not cross-checked. The storey's thickness is `null` with a reason when no flat floor slab is left, or when the inclined slabs' plan area could change which group covers most of the area (largest group ≤ second group + inclined area). Otherwise the value stands, at medium confidence, and the method says the inclined slabs were left out. A slab inclined over less than half of its area (a partial ramp) keeps its vertical extent as its thickness, which is then too large; `SLAB_THICKNESS_VARIES` flags it when it differs from the other slabs. On P05 to P08 no floor slab is inclined (27 November 2026).

**Q77. The second measurer.** (open; addendum 2, B5 Should)
Choice: a second architect fills a copy of the same template as `<ID>.second.csv`, with an optional `<ID>.second.meta.json` (at least `measured_by`), without seeing the first measurer's file or any extractor output. The evaluator compares the two files row by row: rows match on parameter and storey, and rows with coordinates also on position (segment midpoint or point, nearest first within 0.5 m, as for the extractor). Values are compared with the same kinds and tolerances as extractor against human; columns by the distance between their centres; `null` in both files agrees. RESULTS.md lists, per model, the rows compared, the rows in one file only, how many agree within the tolerances, the human-to-human deviation and, beside it, the extractor-to-first-human deviation. A disagreement between humans is not a failing check. The first file stays the reference for the extractor. When both metadata files name the same measurer, RESULTS.md says so. The architect pack never contains a `.second.csv` (B6).

**Q78. Attaching windows and doors by geometry.** (open; addendum 2, B8 Should)
Choice: only an IfcWindow or IfcDoor with no IfcRelFillsElement at all is attached by geometry; one whose host wall is not a supporting wall of the segment stays unattached, as in A3 (Q48). Its centre (the middle of its extent along and across the segment) must lie within 0.3 m of the segment's line, on either side, and project inside the segment; its lowest point must lie in the storey's band. Confidence medium (trigger `attached_by_geometry`); evidence is the element alone; `attached_by` is `"geometry"` (elements attached through their host wall say `"host wall"`). Q73 applies: an element is listed on the nearest segment only. Effect on 27 November 2026: P08 now attaches 198 of its 259 windows and 27 of its 205 doors (5 and 0 before); P05, P06 and P07 do not change, because their windows and doors all have a host-wall relationship.

## Added after the dry run of the team instructions (28 Nov 2026)

**Q79. Storey numbering in the Grasshopper reader.** (closed; changed by hand on 28 November 2026, outside the addenda)
The reader's `storey` input was a 0-based index with −1 for all storeys, while the result numbers storeys from 1 (`index`, Q46). The team instructions mixed the two. Choice: `storey` = 0 shows all storeys, and 1 to N shows that storey, counted from the lowest; None or a negative value also shows all. A number above N raises an IndexError that names the valid range. `info` lists the storeys from 1. Changed in `grasshopper/core.py`, `grasshopper/lynxtrace_reader.py`, `tests/test_grasshopper.py`, `docs/grasshopper.md` and `docs/usability-test.md`. No extraction definition and no result file changes.

## Addendum 3 (v0.2.1), recorded in N8 (28 Nov 2026)

**Q74 closed by addendum 3, C2.** Groups whose areas are within 0.01 m² of the largest are equal, and the one whose centroid has the smaller x, then the smaller y, is the floor plate. When another group has at least 90 % of the plate's area, `PLATE_NOT_UNIQUE` names both and the outline and the values derived from it are low confidence. P07 "Level 2" (two groups of 59.37 m²) and "Level 1" (64.91 and 64.78 m²) now carry the warning; their values did not change.

**Q80. What counts as touching.** (open; addendum 3, C1)
Choice: both elements are grown by half a millimetre (the snap grid, mitre joins) and intersected; that intersection is the contact zone of a direct connection (for an overlap, the overlap plus a thin rim; for a touch, a strip about 1 mm wide along the line where they meet). Its area divided by 1 mm is the contact length, which must be at least 0.02 m (`TOUCH_MIN_LENGTH`, the length below which outline edges are collapsed). Two corners meeting at a point are not a direct connection; the joint closing may still bridge them.

**Q81. Slab elements.** (open; addendum 3, C1)
Choice: an element is one connected polygon of a floor slab's plan projection. A slab whose plan has two separate polygons gives two elements with the same GlobalId. A single element that runs from inside to outside (a balcony cast with the floor) is never divided.

**Q82. Bridges between elements.** (open; addendum 3, C1)
Choice: the joint closing (0.05 m) and the wall-gap closing (0.60 m, kept where walls cover at least 80 %) run on the union as in B2. A closing piece connects two elements that are not yet connected (directly; for the wall-gap stage also not by a joint) and are at most the stage's gap apart (plus 1 mm). The contact zone of that connection is the part of the piece within the two elements' distance plus 1 mm of both. Why: one closing piece can run along several slabs (in `S6_split_slabs_terrace` the joints between the strips and the joint under the terrace form one piece), and only the part between two slabs decides whether their connection is cut. This refines B2's "a piece that touches two or more parts": a slot between two slabs that both touch a third slab is now a bridge, because the third slab can be cut away (`S6_split_slabs_balcony`).

**Q83. Building each group's polygon.** (open; addendum 3, C1)
Choice: pass 1 decides the groups; pass 2 builds each group's polygon with the B2 joining run on that group's elements alone (joints, then wall gaps covered by walls), skipping a piece that the cut rule would cut (the piece as contact zone, and at least two of the elements it touches lying mostly outside the external walls). `slab.joined` counts the joints and wall gaps of the plate's group, as in B2. Why: building the polygon from the pass-1 zones would add slivers of joints shared with slabs that were cut away.

**Q84. Which external walls the cut uses.** (open; addendum 3, C1)
Choice: every wall and curtain wall with IsExternal TRUE whose height overlaps the storey's band, whatever storey contains it (the walls B2 already used), for both conditions: the zone within 0.5 m of their footprints, and each slab more than half outside their footprints grown by 0.10 m. A cut's evidence is the external walls within 0.5 m of its contact zone.

**Q85. Relation of a polygon that is not the floor plate.** (open; addendum 3, C1)
Choice: its links to the floor plate's group decide first, then any link. A cut connection gives "beyond an external wall" (with the walls), a wall-gap piece rejected for lack of wall cover gives "gap not covered by a wall", otherwise "gap wider than 0.60 m". In `S6_split_slabs_nowall` the second zone is cut from the porch but separated from the plate by an uncovered gap, so it keeps "gap not covered by a wall".

**Q86. The form of `cut_at_external_walls`.** (open; addendum 3, C1)
Choice: `slab.joined.cut_at_external_walls` is `{"count": n, "walls": [GlobalIds]}`; it counts each cut pair of elements once, in the whole storey, including a cut between two slabs of the plate's group that stay connected by another path (P08 storey 3 has one). The evaluator checks `count` (parameter `slab.joined.cut_at_external_walls`). The ground truth of the four new variants has this row; the earlier fixtures' ground truth is unchanged, and unit tests check their counts.

**Q87. Area and centroid of a group, and what "low" reaches.** (open; addendum 3, C2)
Choice: a group's area is the area of its polygons (net of holes, as the earlier order used); its centroid is the centroid of its polygons, compared to 1 mm. The earlier order rounded areas to 0.01 m², which is not the same as "equal to 0.01 m²" (10.004 and 10.006 m² fell into different buckets); this is now exact and tested. The `ambiguous` trigger reaches the outline, areas, length, width, holes, `joined`, `outlines_other` and, through the outline, the storey's façade segments. The thickness, which comes from all floor slabs of the storey, keeps its confidence.

**Q88. Slabs that lie one over the other are never cut.** (open; a deviation from the letter of C1, recorded as C1 asks)
Read literally, C1 cuts an overlap whose area lies near an external wall even when one slab lies on top of the other (a finish layer, a thickening, two slabs modelled twice). No wall can stand between two such slabs, and the protocol (C3) leaves out only a slab that meets the rest along an external wall. On P08 the literal rule cut 41 connections, 23 of them between slabs whose overlap covers most of the smaller slab; on "04 dak" it split two slabs of 5.75 and 5.22 m² at the same place into two other polygons. Choice: a connection between two slabs whose overlap covers at least half of the smaller one is never cut. The five outcomes of C1 are kept: a balcony overlapping the plate by a strip under the wall is still cut (tested). With the choice, P08 has 18 cuts; the only value it changes against the literal rule is the number of other polygons on "04 dak" (2 to 1). A human should confirm the threshold of one half.

**Q89. A short contact decides.** (open; addendum 3, C1)
P08 "03 derde verdieping": a band of nine slabs (37.65 m²) around the inner floor touches it over about 0.03 m only, near external walls. The cut separates it, and the floor plate falls from 271.20 to 233.54 m² (gross). Before C1 the touch merged both in the union, which is what addendum 3 observed. The result does not hang on the 0.02 m threshold: with it raised to 0.05 m, so that this contact is no direct connection, the plate is still 233.54 m² (checked on 28 November 2026). Choice: as defined; the band is listed under `outlines_other`, "beyond an external wall".

**Q90. Rounding the engine's vertices.** (open; addendum 3, C4)
The second cross-platform comparison found P08 differences above 1 mm. Cause (shown with `tools/perturb_check.py`): coordinates exactly half-way between two points of the 0.5 mm snap grid (27 on P08's floor slabs) are rounded either way by last-bit differences, and the collapse of edges shorter than 0.02 m amplifies the resulting topology change to millimetres. Choice: every vertex from the geometry engine is rounded to 0.1 micrometre (7 decimals of a metre) before anything else uses it (`geometry.canonical_vertices`). This is not a wider tolerance: 0.1 micrometre is 5,000 times finer than the snap grid and 10,000 times finer than the 1 mm tolerance. It makes the snap rounding the same on every system unless the engine's output differs by more than 0.05 micrometre. The sensitivity to the snap grid itself stays; a human should decide whether the snap or the short-edge collapse should change after the definitions are frozen. The code of v0.2.1 has not run on a second system.
