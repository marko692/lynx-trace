# Known limits of v0.2

These limits are deliberate for a proof of concept, or follow from the specification. None of them is hidden in the results.

## Scope

- The façade line is the **slab edge** (since B2, the edge of the floor plate). A floor slab that stops inside the walls forms façade planes of its own (P05: the attic floor slab lies 0.1 m inside the storey below, so its four segments start four new planes). Whether the façade line should be the outer face of the supporting wall is open, to be confirmed with the AMALTEA mentor in month 1 (Q71, beside Q40); `offset_slab_to_wall` gives the distance between the two lines. Curtain-wall panel detail, mullion grids, openings in walls and façade depth are not extracted. Curtain walls only count as supporting walls of a segment.
- No editing or writing of IFC files, no fallback editor for reference points, no web application, no API, no database. These belong to the funded project.
- Grid north from a map conversion is reported, but nothing is transformed into map coordinates.

## Definitions that may surprise on real models

- A **roof slab** is recognised by its type (ROOF), by being part of an IfcRoof, or, for a slab with no type, by a top surface inclined by more than 5 degrees over more than half of its area (B1, Q75). A pitched slab typed FLOOR stays a floor slab. A ramp modelled as an untyped slab steeper than 5 degrees is treated as a roof slab.
- A floor slab whose top surface is inclined over **less than half** of its area (a partial ramp) keeps its vertical extent as its thickness, which is then too large (Q76).
- When a storey's slabs form **two polygons of equal area**, a stable sort decides which is the outline (Q74; P07 "Level 2").
- **Slabs with no type** are included (medium confidence); slabs typed anything other than LANDING (for example ROOF or USERDEFINED) are included.
- Elements without a storey container are assigned by Z (Q6). Elements more than 0.5 m below every storey are left unassigned and appear only in building-level values.
- **Walls without IsExternal** support façade segments if they pass the geometric test (Q17). An interior wall lying within 0.5 m of a slab edge along its whole footprint would be counted.
- **Curtain wall mullions** are excluded from the proxy rule by type or by being part of a curtain wall (Q22). A mullion modelled as a free-standing IfcMember with no type would be reported as a column.
- The **minimum rotated rectangle** of a near-square footprint has an ambiguous long axis; its rotation is then low confidence (Q21).
- `floor_to_floor` of the top storey uses the highest roof or slab. A parapet modelled as a slab, or a roof storey with its own slab, changes it.
- `offset_slab_to_wall` uses the outermost vertex of each supporting wall; a wall with a projection (pilaster, cornice) reports the projection.
- The `shape` label of a column is informative only. Sections are measured on the tessellated mesh (0.1 mm deflection, Q32).
- A storey whose slabs form several separate polygons uses the largest as its outline; façade segments come only from that polygon. The others are listed in `outlines_other`.

## Openings and façade planes (addendum 1)

- The clear height uses three samples per segment, 0.25 m inside the outline. A beam, bulkhead or slab step between the samples is not seen. Beams (IfcBeam) are never treated as "the slab above".
- An IfcRoof or a roof part counts as the slab above (Q41). A sloped roof gives the clear height at the sample points only.
- Façade planes group segments by direction and line only. Two wings whose façades lie on one line form one plane, with a gap that is not counted in its length but is inside its extent.
- `columns_along` lists every column element, so a column grid repeated on several storeys appears once per storey; `bays` merge positions within 1 mm.
- The open-façade total area is the gross area, floor to floor (Q44). The clear opening area is reported per storey.
- Existing windows and doors (A3) are found through their host-wall relationship, or, when they have none at all, by their position within 0.3 m of the slab edge (Q78, medium confidence). A window whose host wall is not a supporting wall of the segment, and windows in curtain walls, are not listed. Their sizes come from the element geometry, which may include frames and linings. Each element is listed on one segment at most (Q73).
- **Windows and doors attached, measured again after B2 and N7 (27 November 2026).** Each storey counts the windows and doors in its band and how many were attached (B8, Q72). Over all storeys: P05 11 of 11 windows and 2 of 5 doors; P06 176 of 206 windows and 0 of 77 doors; P07 1 of 22 windows and 0 of 14 doors; P08 198 of 259 windows and 27 of 205 doors. The counts include interior doors, which can never be attached. On 26 November the extractor attached 1 of the 38 windows and doors in P07 and 0 of the 464 in P08 (addendum 2, finding 4). After B2, P08 attached the five windows of storey 5; after the geometric attachment of N7 (Q78), 220 more of the 390 P08 elements that have no host-wall relationship, at medium confidence. In P05 to P07 every window and door has a host-wall relationship; where they are not attached, the host wall fails the 0.5 m support test against the slab edge.

## Floor plates (addendum 2, B2)

- The joining thresholds (0.05 m, 0.60 m, 80 % wall cover, external walls) are conventions. A wall gap whose closing also fills a concave corner next to it can fall below the 80 % cover and stay open.
- Walls marked IsExternal TRUE between two slabs keep them apart, even where both slabs are inside the building (for example a party wall exported as external).
- A clear-height sample that falls into a construction joint hits no slab and is skipped (Q58).

## Inputs

- IFC2X3 and IFC4 are supported. IFC4X3 is read on a best-effort basis with a warning.
- Slab quantity sets are cross-checked for IFC4 (`Qto_SlabBaseQuantities`) and, since 27 November 2026, for IFC2X3 (`NominalWidth`, `GrossArea`, `NetArea` in any element quantity, Q13). Exporters may fill these quantities by their own rules: on P08 (ArchiCAD 18) 16 slabs disagree with their geometry by 6 % to 100 %, which makes the slab areas of storeys 3 to 6 low confidence. The values themselves come from geometry.
- A truncated file is detected by its missing `END-ISO-10303-21` terminator, because IfcOpenShell reads a truncated file without error.
- A model with several IfcBuilding entities is treated as one building, with a warning.
- The IFC context's WorldCoordinateSystem is not applied to true north; a warning is written if it is rotated.

## Evidence

- True north and the map conversion have no GlobalId of their own. Their evidence is the IfcProject GlobalId plus a `path` to the attribute.

## Verification

- **One machine:** two runs with `--deterministic` give byte-identical files on the same machine (tested).
- **Across operating systems** only what a comparison measured is stated. On 27 November 2026 an independent review reran the repository of 26 November on Ubuntu with Python 3.12.16 and the pinned packages: 410 tests passed, 25 of 25 fixtures regenerated byte-identical, and the benchmark reproduced with 0 failing checks; 25 of 29 result files were identical to the Windows files. The other four differed as described under "Differences between systems" below. The code of addendum 2 (from N1 on) has not yet been compared across systems: `.github/workflows/ci.yml` does that on Windows, Ubuntu and macOS, but it has not run, because the repository has not been published (rule R11). Development and all local tests use Windows 11 with Python 3.12.

- **Processing times** are measured on a laptop and vary with its load. On 27 November 2026 the same P08 extraction took 14 s in one run and 36 s in another; the IfcOpenShell geometry stage alone took 7 s and 23 s, with unchanged code. It happened again on 28 November: 37.8 s and 13.8 s within the hour (geometry stage 22 s and 7 s). The benchmark figures in RESULTS.md come from the quiet run. Re-measure on an idle machine before quoting a time.

## Differences between systems (finding 5 of addendum 2)

- **Order of list items** (P06 columns, P07 other outlines): sort keys used coordinates rounded to 6 decimals, so floating-point noise could decide the order. Since N3 every list is sorted on coordinates rounded to the output precision (3 decimals, areas to 0.01 m²) and then on the GlobalId, and `lynxtrace compare --tolerance` ignores order.
- **Fill ratio of a round column** (S3: 0.785263 on Windows, 0.784012 on Linux): the ratio depends on how the geometry engine tessellates the circle (on Windows the 0.5 m column's footprint has 187 vertices) and on which of many nearly equal minimum rectangles is chosen. The Linux value is consistent with a coarser tessellation; the Linux mesh was not inspected. The shape label (circular, 0.74 to 0.80) and the section (within 1 mm) were the same on both systems, and `compare --tolerance` compares the fill ratio as an area difference against 0.01 m².
- **Number of façade planes** (P08: 113 on Windows, 112 on Linux; open-façade length 335.728 against 335.741 m): **a threshold decides a grouping on noisy geometry.** In the 26 November P08 result, 14 pairs of segments lie close to the grouping limits of 0.1 degrees and 10 mm; for example, segments on storeys 2 and 3 differ by 0.1007 degrees, and another pair is offset by 10.19 mm. In the result after N2 one pair is offset by exactly 10.0 mm. A difference of a few micrometres in the vertices between two systems then decides whether two segments share a plane, and with it the plane count and the union length. The tolerance was not widened; it stays at 0.1 degrees and 10 mm, and the effect is reported here.
- **Lean of a column** (P08: 0.0 against 0.01 degrees): a lean of about 0.005 degrees rounds to either value; the difference is below the 0.01-degree tolerance.
- The Grasshopper component script has never run inside Rhino (see `docs/grasshopper.md`).
- Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models. No accuracy is claimed for real models until human ground truth exists.

## Seen on the public models (27 Nov 2026, v0.2, no ground truth yet)

- **Building height** starts at the lowest FLOOR or BASESLAB slab, which may be a basement floor (P06: from −3.0 m).
- **Roof slabs** are now kept out of the floor plates (B1): the attic storeys of P05 and P06 report the attic floor slab only (thickness 0.2 m and 0.3 m instead of a vertical extent of 3.406 m on P05), and P07 "Roof" contains only roof slabs, so its slab values are `null` and it no longer counts as a storey. Before-and-after values are in REPORT.md section 2.
- **Slivers between slabs** below 0.01 m² or narrower than 5 mm are no longer counted as holes (B3; P07 "Level 1": 56 mm by 0.43 mm; P08 "00 begane grond": one sliver). They are listed in `HOLE_IGNORED` warnings.
- **Joints between slabs** were closed on P08 storeys 4 (six joints up to 0.012 m) and 6 (one of 0.044 m). On P08 storey 4 the plate grew by 80 m²; all 20 segments of that storey with a `null` clear height lie on the added part, where no slab or roof lies above the sample points, so the storey's opening total is `null` too (Q43).
- **Finish-floor layers** exported as IfcSlab FLOOR (P07: wood and tile finishes) are floor slabs by definition 7.3 and join the storey's outline and thickness statistics.
- **Quantity sets that disagree with the geometry**: see "Inputs" (P08).
- Elements whose geometry IfcOpenShell cannot produce are left out with a GEOMETRY_FAILED warning (P08: four walls).
