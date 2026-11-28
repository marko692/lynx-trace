# Parameter definitions (LYNX TRACE v0.2.1)

Addendum 1 adds the **opening dimensions** of each façade segment (A1 below) and **façade planes** across storeys with the **open façade** totals (A2 below). The call's terms "open façade", "opening dimensions" and "floor heights" are used where they apply: the floor heights are `floor_to_floor` (7.1) and the clear height of each opening (A1).

Addendum 2 (v0.2) changes three definitions: floor and roof slabs (B1, in 7.3), one floor plate from several slabs (B2, in 7.3) and holes too small to be openings (B3, in 7.3). Addendum 3 (v0.2.1) revises the floor plate: external walls separate slab elements however they meet (C1) and a tie rule decides between floor plates of equal area (C2). Every change is recorded with its date, reason and the models it affects in `definition-changes.md`.

These are the definitions the extractor implements and the evaluation checks. The human ground-truth protocol (`ground-truth-protocol.md`) uses the same definitions in plainer words. Where the specification left a choice open, the choice is marked with its number in `QUESTIONS.md` (for example Q16).

## General

- **Units.** Metres, square metres, decimal degrees. Values are rounded only when written: 0.001 m, 0.01 m², 0.01 degrees, 7 decimals for latitude, longitude and unit vectors, 6 decimals for ratios. Internally full double precision is kept.
- **Coordinates.** The IFC project coordinate system (the world coordinates of the model after all placements), Z up. Nothing is moved or rotated.
- **Geometry engine.** IfcOpenShell 0.9.0.post1 with world coordinates. The engine returns metres whatever the project unit; this is proven by the `S2_mm` fixture. Attribute values (storey Elevation, RefElevation, quantity values) are in project units and are multiplied by the unit scale. Curved surfaces are tessellated with a linear deflection of 0.1 mm and an angular deflection of 0.1 rad (Q32).
- **Vertex rounding.** Every vertex the geometry engine returns is rounded to 0.1 micrometre (7 decimals of a metre) before anything else uses it, so that last-bit differences between systems cannot decide a later rounding to the 0.5 mm grid (addendum 3, C4; Q90).
- **Plan projection.** An element's plan shape is the union of its triangles projected onto the XY plane. Coordinates are snapped to a 0.5 mm grid before every union; afterwards each vertex is put back to the nearest original vertex within 0.5 mm, so no precision is lost (Q4).
- **Missing values.** A value that cannot be computed is `null` with a `reason`. A computed value always lists the GlobalIds of the IFC elements it came from (`evidence`).

## Tolerances

| Constant | Value | Used for |
|---|---|---|
| Coordinate snap before any 2D union | 0.0005 m | plan unions |
| Collinear merge, angle | 0.1 degrees | outline clean-up, together with the distance (Q30) |
| Collinear merge, distance | 0.001 m | outline clean-up, together with the angle (Q30) |
| Minimum façade segment | 0.02 m | shorter edges are collapsed (Q29) |
| Wall search distance | 0.5 m | wall support of a façade segment |

All constants live in `src/lynxtrace/tolerances.py`.

## 7.1 Storeys

- The storeys are the IfcBuildingStorey entities, sorted by elevation; storey 1 is the lowest.
- `elevation` is the Elevation attribute in metres. If it is missing, the Z of the storey's placement is used and the confidence is medium. If the attribute and the placement differ by more than 1 mm, a warning is written.
- `floor_to_floor` is the next storey's elevation minus this storey's elevation. For the top storey it is the top of the highest roof or slab (Z_top, see 7.2) minus this storey's elevation, and the method text says so. If the attribute disagrees with the placement, the top storey's value has low confidence (Q31).
- An element belongs to the storey that contains it. Containment through an aggregate (a slab inside an IfcRoof) or a space counts (Q7). An element with no storey container is assigned by the lowest Z of its geometry: the highest storey whose elevation is at most 0.5 m above that Z (Q6). A warning names each such element.

## 7.2 Building height

- `building.height` = Z_top − Z_base.
- Z_top is the highest vertex Z of all IfcSlab elements (any type) and all IfcRoof elements and their parts (Q10).
- Z_base is the top Z of the eligible slab whose top is lowest (Q9). Eligible: IfcSlab of type FLOOR or BASESLAB (type from the occurrence or its type object). If none exists, slabs with no type or NOTDEFINED are used and the confidence is medium (Q8).
- Evidence: the element that sets Z_top and the element that sets Z_base.
- `building.storey_count` is the number of storeys that contain at least one floor slab (7.3). A storey with only roof slabs does not count.

## 7.3 Slab dimensions, per storey

- **Floor slabs and roof slabs** (addendum 2, B1). A roof slab is an IfcSlab whose predefined type is ROOF, or that is a part of an IfcRoof (any aggregate ancestor, Q49). A floor slab is any other IfcSlab except LANDING. The slabs of a storey for every value below are its floor slabs. A floor slab with no type or NOTDEFINED is included and the confidence is medium. Roof slabs are listed per storey under `roof_slabs` (GlobalId and plan outline); they still set Z_top and the top floor-to-floor (7.1, 7.2) and still count as the slab above (A1). A storey with only roof slabs returns `null` slab values with the reason "the storey contains only roof slabs". **Inferred roof slabs** (B1 Should, Q75): a slab with no type or NOTDEFINED, not part of an IfcRoof, whose top surface is inclined by more than 5 degrees over more than half of its plan area is a roof slab too; it is listed with `"inferred": true`, a `SLAB_INFERRED_ROOF` warning names it, and the slab values of its storey are medium confidence.
- The plan shapes of these slabs are united (see General). `outline` is the exterior ring of the largest resulting polygon, counter-clockwise, collinear vertices merged, starting at the vertex with the lowest Y and then the lowest X. Other polygons are listed in `outlines_other`.
- `gross_area` is the area inside the exterior ring. `area` is that minus the holes. `holes` gives their count and total area (`{"count": n, "area": a}`, Q34). An interior ring below 0.01 m², or narrower than 5 mm (it vanishes under an inward buffer of 2.5 mm), is too small to be an opening: it is filled into `area`, not counted, and listed in a `HOLE_IGNORED` warning (addendum 2, B3).
- **One floor plate from slab elements** (addendum 2, B2, revised by addendum 3, C1 on 28 November 2026). An element is one connected polygon of a floor slab's plan projection (Q81). Two elements are connected when they overlap or touch along at least 0.02 m (Q80), or when a bridge lies between them: a joint up to 0.05 m, closed by a closing with mitre joins, or a wall gap up to 0.60 m where wall footprints (every IfcWall and IfcCurtainWall overlapping the storey's band, any IsExternal value, any storey) cover at least 80 % of it (Q82). A connection is **cut** when at least half of its contact zone (the overlap, the strip where the elements touch, or the part of the bridge between them) lies within 0.5 m of walls with IsExternal TRUE in the band, and each of the two slabs has more than half of its area outside those walls grown by 0.10 m (`EDGE_STRIP_MARGIN`), so that an edge strip under an external wall stays in the plate (Q84). Two slabs whose overlap covers at least half of the smaller one lie one over the other and are never cut (Q88). Walls without IsExternal never cut. The elements that stay connected form groups; each group's polygon is built with the joining of B2 on its own elements (Q83). The **floor plate** is the group with the largest area; `outline` and every value derived from it use the floor plate. `slab.joined` gives the number of joint and wall-gap bridges in the plate, the largest gap closed (diameter of the largest circle inside the bridge, Q55), the walls that justified wall-gap bridges, and `cut_at_external_walls` (`{"count", "walls"}`, every cut in the storey, Q86). `outlines_other` lists the other groups' polygons, each with `ring`, `area`, `relation` ("beyond an external wall", "gap not covered by a wall" or "gap wider than 0.60 m", decided by the links to the floor plate first, Q85) and `evidence`; a `SLAB_BEYOND_EXTERNAL_WALL` warning lists the slabs left out beyond external walls with their areas. A façade segment that runs along a wall-gap bridge lists the bridge's slabs and walls in its evidence. Confidence: joints do not lower it; a wall-gap bridge makes the plate values medium (`slabs_joined_across_wall`); a bridge across a wall without IsExternal makes them low (`ambiguous`, warning `SLAB_JOINED_UNKNOWN_WALL`). **The thresholds (0.05 m, 0.60 m, 80 %, 0.5 m, 0.10 m, one half, 0.02 m) are conventions**, set after looking at P07 and P08.
- **Floor plates of comparable size** (addendum 3, C2). Groups whose areas are equal to 0.01 m² are equal; of these, the floor plate is the one whose centroid has the smaller x, then the smaller y (to 1 mm; Q87). When another group has at least 90 % of the floor plate's area, a `PLATE_NOT_UNIQUE` warning names both, and the outline and every value derived from it (areas, length, width, holes, `joined`, `outlines_other`, the storey's façade segments) are low confidence (`ambiguous`).
- `length` and `width` are the long and short sides of the minimum-area rotated rectangle of the outline.
- `thickness`: each slab's vertical extent. Thicknesses that agree within 1 mm form a group; the group with the largest plan area wins; its area-weighted mean is reported (Q15). If the slabs differ by more than 5 mm, a warning lists them. A floor slab whose top surface is inclined by more than 1 degree over more than half of its plan area has no thickness, because a vertical extent is not a thickness (B1 Should, Q76): it is left out and named in a `SLAB_INCLINED` warning. The storey's thickness is then `null` with a reason if no flat floor slab is left, or if the inclined slabs' area could change which group wins; otherwise it stands at medium confidence.
- Cross-check (Q13, Q14): for IFC4 files, each slab's `Qto_SlabBaseQuantities` `Width` (thickness), `GrossArea` and `NetArea` are compared with that slab's own geometry. More than 10 mm or 1 % apart: low confidence and a warning. A slab without the quantity set: medium ("no cross-check available"). For IFC2X3 files, `NominalWidth` (thickness), `GrossArea` and `NetArea` in any IfcElementQuantity of the slab are compared in the same way; IFC2X3 names no quantity set for slabs (Q13, checked on 27 November 2026 against the IFC2x3 TC1 documentation of IfcSlab).
- A storey without slabs returns `null` values with a reason.

## 7.4 Façade segments, per storey

- The façade line is the slab edge (the edge of the floor plate since B2). The segments are the edges of the storey's outline, in counter-clockwise order. A floor slab that stops inside the walls therefore gives segments, and façade planes, of its own; whether the façade line should instead be the outer face of the supporting wall is open (Q71, with the AMALTEA mentor).
- `start`, `end`, `length`; `height` = the storey's `floor_to_floor`.
- `azimuth`: direction of the outward normal, clockwise from true north, 0 to 360. For an edge direction d on a counter-clockwise ring the outward normal is (d.y, −d.x).
- `plane`: origin = segment start at the storey elevation; normal = the outward normal (Q19).
- **Wall support.** Candidates are IfcWall elements with `Pset_WallCommon.IsExternal` true, IfcWall elements without that property (they make the segment medium confidence, Q17), and every IfcCurtainWall. A curtain wall without its own body uses the footprints of its parts (Q20). Only candidates whose height range overlaps the storey's band (elevation to elevation + floor_to_floor) by more than 0.01 m are considered (Q33). A candidate supports a segment when every vertex of its plan footprint lies within 0.5 m of the segment's line and at least half of its own projected length falls inside the segment (Q16).
- `wall_coverage`: share of the segment's length covered by the projections of the supporting walls.
- `offset_slab_to_wall`: for each supporting wall, the largest signed distance of its footprint along the outward normal (its outer face); the median of these. Positive means outside the slab edge (Q18). With no supporting wall, `null` with a reason, and `wall_coverage` is 0.
- `building.footprint.length` and `.width`: sides of the minimum-area rotated rectangle of the union of all storey outlines. `rotation`: azimuth of its long side, 0 to 180. If the sides differ by less than 1 mm the axis is ambiguous: low confidence and a warning (Q21).

## A1 Façade opening, per segment (addendum 1)

Every façade segment carries an `opening` object: the opening dimensions of that part of the façade.

- `length`: the segment length, the slab-edge run available to the façade.
- `clear_height`: the underside of the slab above minus the top of this storey's slab. It is sampled on vertical lines at the segment's quarter points and midpoint, 0.25 m inside the outline. At each sample, the top is the highest point of this storey's slabs, and the underside is the lowest bottom of any element above it by more than 1 mm: an IfcSlab other than LANDING, or an IfcRoof or its parts, from any storey (Q41). The smallest value over the samples is reported (Q42). If the element above a sample is inclined by more than 1 degree, the value is kept, its confidence is at most medium, and the method text says that it holds at the sample points only (addendum 2, B1; Q50). Samples outside the outline or off this storey's slab are skipped; with no slab or roof above any sample the value is `null` with a reason.
- `floor_to_floor`: the segment's `height`.
- `area`: `length` × `clear_height`.
- `slab_top`: the top of this storey's slab at the deciding sample.
- `evidence`: the GlobalIds of the lower slab and of the element above.

Per storey: `facade.total_length` (sum of the segment lengths) and `facade.total_opening_area` (sum of the opening areas; `null` with a reason if any opening area is `null`, Q43).

## 7.5 Columns, per storey

- Every IfcColumn with geometry.
- `position`: centroid of the plan footprint. `base_z`, `top_z`: the vertical extent of the mesh.
- `section`: the two sides of the minimum-area rotated rectangle of the footprint, larger first. `shape`: `rectangular` when the footprint fills at least 98 % of that rectangle, `circular` between 74 % and 80 %, otherwise `other`. Informative only. `fill_ratio` is reported.
- The bottom and top footprints are the flat faces at the lowest and highest Z. If the line between their centroids leans more than 1 degree from vertical, the column is `inclined`, `bottom_point` and `top_point` are reported, and `section` is taken from the bottom footprint (Q23). `lean` is the angle in degrees.
- **Proxy rule.** An IfcBuildingElementProxy or IfcMember is reported as a column when it is at least 2.0 m high, its height is at least four times its largest plan dimension, its footprint is at most 1.5 m², and it leans less than 1 degree. Confidence medium; the method text names the rule. IfcMember elements typed MULLION or PLATE, or that are parts of an IfcCurtainWall, are not tested (Q22).
- A column is reported once, at its containing storey. `spans_storeys` lists every storey whose elevation lies at or above base_z − 0.01 m and below top_z − 0.01 m, when there is more than one (Q24).

## A3 Existing openings, per segment (addendum 1, Should)

`existing_openings` lists the IfcWindow and IfcDoor elements in the walls that support the segment: the host wall is found through IfcRelFillsElement, IfcOpeningElement and IfcRelVoidsElement and must be a supporting wall of the segment; the element's centre must lie on the segment and its lowest point in the storey's band (Q48). Each entry gives `global_id`, `ifc_class`, `center` (plan), `position` (centre along the segment from its start), `start`, `end`, `width`, `sill_height` (above the slab top), `height`, `evidence` (element and host wall) and `confidence`. All values come from the element's geometry. `attached_by` says how the element was found: `"host wall"` as above, or `"geometry"` (B8 Should, Q78): an element with no host-wall relationship at all is attached when its centre lies within 0.3 m of the segment's line and projects inside the segment, and its lowest point lies in the storey's band; its confidence is medium and its evidence is the element alone. An element that qualifies for several segments of the storey is listed only on the segment whose line is nearest to its centre (on a tie, the first in order; Q73).

`storey.facade.existing_openings` (addendum 2, B8) counts the IfcWindow and IfcDoor elements whose lowest point lies in the storey's band (elevation − 0.01 m to elevation + floor-to-floor − 0.01 m): `windows_in_band`, `doors_in_band`, and how many of each are listed on one of the storey's segments (`windows_attached`, `doors_attached`). Interior doors count. A storey without a band gives `null` with a reason (Q72).

## A2 Façade planes and the open façade (addendum 1)

`building.facade_planes` groups the façade segments of all storeys that lie on one vertical plane: direction within 0.1 degrees (same orientation) and both end points within 10 mm of the plane's line (Q44). Segments are taken from the lowest storey up; each joins the first plane that accepts it.

- `origin` (start of the plan extent, at the lowest slab top), `direction` (plan unit vector), `normal` (outward), `azimuth` (of the normal, clockwise from true north).
- `extent`: the first and last point of the members along `direction`.
- `length`: the measure of the union of the members' intervals along `direction`; gaps are not counted.
- `height`: the highest slab top plus floor-to-floor among the members, minus the lowest slab top among them. The slab top is the sampled `opening.slab_top`; the storey elevation is used if it could not be sampled (medium confidence).
- `area`: the sum of the members' length × floor-to-floor, so set-back storeys count with their shorter length.
- `storey_levels`: the slab-top Z of each member storey.
- `segments`: references to the members by `storey_index` (1-based, as `storeys[].index`) and `segment_position` (0-based position in that storey's `facade_segments`) (Q46).
- `columns_along`: every column of a member storey within 1.0 m of the plane's line in plan whose distance along `direction` falls inside the extent: `distance` from `origin`, `global_id`, `storey_index` and signed `offset` (Q45). Sorted by distance.
- `bays` (Should): the distances between consecutive distinct column positions (positions within 1 mm count as one).
- `method`, `evidence` (union of the members' evidence) and `confidence` (lowest among the members).

`building.open_facade.total_length` is the sum of the plane lengths; `building.open_facade.total_area` is the sum of the plane areas (`null` if any is `null`). The call's "total length and width of the open façade" is read as the length and height of each façade plane, together with the building's overall length and width (`building.footprint`). This reading is to be confirmed with the AMALTEA mentor in month 1 (Q40).

## 7.6 Orientation

- True north is the TrueNorth of the main 3D geometric representation context: the first context in `IfcProject.RepresentationContexts` with type `Model` and dimension 3 (never a sub-context).
- `project.true_north.value` is the unit vector [x, y] in project coordinates, with `path` to the attribute and the IfcProject GlobalId as evidence.
- The azimuth of a plan direction d is (atan2(d.x, d.y) − atan2(n.x, n.y)) in degrees, modulo 360, where n is true north.
- If TrueNorth is absent, the IFC default applies: the project's positive Y axis, `"assumed": true`, confidence low. Every azimuth of that model then has low confidence.

## 7.7 Geolocation

- `site.latitude`, `site.longitude`: IfcSite RefLatitude and RefLongitude, compound angles (degrees, minutes, seconds, millionths of a second, one sign), converted to decimal degrees. Missing, mixed signs, or exactly 0 and 0 for both: `null` with a reason.
- `site.elevation`: RefElevation in metres.
- `site.map_conversion`: eastings, northings, orthogonal height (metres), rotation (degrees, anticlockwise, from XAxisAbscissa and XAxisOrdinate), scale and CRS name, as written. IFC4: `IfcMapConversion` on the main context with its `IfcProjectedCRS` (lengths in its MapUnit, or the project unit if none). IFC2X3: the `ePSet_MapConversion` and `ePSet_ProjectedCRS` property sets on IfcProject. A missing field stays `null`; no default is applied.
- The map-conversion rotation is grid north. It is never mixed with true north.
