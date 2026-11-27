# Known limits of v0.1

These limits are deliberate for a proof of concept, or follow from the specification. None of them is hidden in the results.

## Scope

- The façade line is the **slab edge**. Curtain-wall panel detail, mullion grids, openings in walls and façade depth are not extracted. Curtain walls only count as supporting walls of a segment.
- No editing or writing of IFC files, no fallback editor for reference points, no web application, no API, no database. These belong to the funded project.
- Grid north from a map conversion is reported, but nothing is transformed into map coordinates.

## Definitions that may surprise on real models

- A **roof slab contained in a floor storey** is merged into that storey's outline and thickness (spec 7.3, Q12). Real exporters often do this.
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
- Existing windows and doors (A3) are found only through their host-wall relationship; windows without it, and windows in curtain walls, are not listed. Their sizes come from the element geometry, which may include frames and linings.

## Floor plates (addendum 2, B2)

- The joining thresholds (0.05 m, 0.60 m, 80 % wall cover, external walls) are conventions. A wall gap whose closing also fills a concave corner next to it can fall below the 80 % cover and stay open.
- Walls marked IsExternal TRUE between two slabs keep them apart, even where both slabs are inside the building (for example a party wall exported as external).
- A clear-height sample that falls into a construction joint hits no slab and is skipped (Q58).

## Inputs

- IFC2X3 and IFC4 are supported. IFC4X3 is read on a best-effort basis with a warning.
- Slab quantity sets are cross-checked only for IFC4 (`Qto_SlabBaseQuantities`). IFC2X3 base-quantity names are not verified (Q13), so IFC2X3 slab values are at most medium confidence.
- A truncated file is detected by its missing `END-ISO-10303-21` terminator, because IfcOpenShell reads a truncated file without error.
- A model with several IfcBuilding entities is treated as one building, with a warning.
- The IFC context's WorldCoordinateSystem is not applied to true north; a warning is written if it is rotated.

## Evidence

- True north and the map conversion have no GlobalId of their own. Their evidence is the IfcProject GlobalId plus a `path` to the attribute.

## Verification

- All tests ran on Windows 11 with Python 3.12 only. macOS and Linux are not tested.
- The Grasshopper component script has never run inside Rhino (see `docs/grasshopper.md`).
- Synthetic results show that the code matches its own definitions. They are not evidence of accuracy on real models. No accuracy is claimed for real models until human ground truth exists.

## Seen on the public models (26 Nov 2026, no ground truth yet)

- **Pitched roof slabs** contained in an attic storey join that storey's outline, and their vertical extent is reported as "thickness" (P05: 3.406 m, with a warning). See Q38.
- **Building height** starts at the lowest FLOOR or BASESLAB slab, which may be a basement floor (P06: from −3.0 m).
- **Slivers between slabs** can survive the 0.5 mm snap and count as holes, even when their area is close to zero (P07: 56 mm by 0.43 mm). See Q39.
- **Finish-floor layers** exported as IfcSlab FLOOR (P07: wood and tile finishes) are slabs by definition 7.3 and join the storey's outline and thickness statistics.
- Elements whose geometry IfcOpenShell cannot produce are left out with a GEOMETRY_FAILED warning (P08: four walls).
