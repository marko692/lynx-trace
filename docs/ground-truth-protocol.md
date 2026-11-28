# Ground-truth protocol for architects

This protocol tells you how to measure the reference values ("ground truth") for the authored models A01 to A04 and the public models P05 to P08. LYNX TRACE will later be compared with your values. The comparison is only worth something if your values are independent.

## The one rule you must not break

**Do not look at any LYNX TRACE output for a model before you have finished measuring it.** That means no result JSON, no RESULTS.md, no `.3dm` export and no Grasshopper preview of that model. If you saw any of them, say so in the metadata file (`"blind": "no"`); the values are then reported as not blind.

## What you receive

You receive one folder, made by `lynxtrace benchmark pack`: the IFC files, the empty templates with their metadata files, this protocol, the authoring brief, the definitions and a list of SHA-256 hashes. It holds no LYNX TRACE result, report, `.3dm` file or code. You receive nothing else until you hand in.

## Declare the scope first

Before you measure, fill in `scope` and `scope_fixed_on` (today's date) in the metadata file, and do not change them afterwards. The evaluator only reads rows inside the scope; rows outside it are listed and not evaluated.

- **Authored models (A01 to A04):** everything. The template already says so.
- **Public and held-out models:** all building and storey values, all columns, the façade segments and opening heights of **two storeys** (the ground storey, which is the one with the main entrance, and the highest storey that has a floor slab), the façade planes that contain those segments, and the existing openings on **one façade of the lower of the two storeys**. Replace the placeholders in the template: the two storey numbers under `facade_segments`, the lower storey under `existing_openings.storey`, and the start and end point of the chosen façade segment under `existing_openings.facade`. Choose them from the model in your authoring tool or viewer, not from any LYNX TRACE output.

## What you hand in

For each building, two files in `benchmark/ground_truth/authored/` (or `public/`):

1. `<ID>.csv`: the template, filled in. Keep the header line. Delete the template rows you do not use and add one row per storey, segment or column as needed.
2. `<ID>.meta.json`: who measured (`measured_by`), the date (`date`), the tool and version you measured with (`tool`), the IFC file name (`ifc_file`), its SHA-256 (`sha256`; on Windows: `certutil -hashfile FILE.ifc SHA256`), and `"blind": "yes"`.

CSV columns: `parameter,storey,x1,y1,x2,y2,value,unit,note`. Use a full stop as the decimal sign. Write `null` in `value` when the model does not contain the information (for example no latitude). Example:

```
parameter,storey,x1,y1,x2,y2,value,unit,note
building.height,,,,,,13.200,m,
slab.area,1,,,,,288.000,m2,
facade.segment,1,0.000,0.000,24.000,0.000,24.000,m,
facade.azimuth,1,0.000,0.000,24.000,0.000,180.00,deg,
column,1,6.000,0.300,,,,m,
column.section.0,1,6.000,0.300,,,0.400,m,
site.latitude,,,,,,46.0569000,deg,
```

### A second measurer (optional)

If a second architect measures the same building, they work from a fresh copy of the same template and hand in `<ID>.second.csv` and `<ID>.second.meta.json` (at least `measured_by` and `date`). They must not see the first architect's file, any extractor output, or each other's work until both have handed in. The scope is the one in `<ID>.meta.json`. RESULTS.md then shows how far the two architects differ, beside how far the extractor differs from the first architect. A difference between two architects is not a failure; it shows how precisely a value can be measured at all.

## Coordinates

Measure all positions in the coordinate system **stored in the IFC file** (the project coordinate system), in metres, Z up. Do not use a survey, shared or site coordinate system that your tool may show instead. If your tool can only show another system, write down how the two relate in the `notes` of the metadata file.

Façade segments and columns are matched to the extractor's results by position (within 0.5 m), so a wrong coordinate system means every segment and column fails to match.

## Storeys

Number storeys from the lowest (`1`) upwards, in order of elevation, including every storey in the file.

## The floor plate

Many values below are measured on the storey's **floor plate**. You can find it in any IFC viewer, without the software (addendum 3, C3):

1. The floor plate is the storey's floor slabs taken together. Stair landings and roof slabs are left out. A roof slab is a slab typed ROOF, a part of a roof, or a slab with no type whose top surface slopes by more than 5 degrees over most of its area.
2. Joints between slabs, and internal walls that stand between slabs, do not divide the plate. A slab that lies on top of another (a finish layer, a thickening) belongs to it, and so does a narrow strip of slab under the external wall itself.
3. A floor slab that meets the rest only along an external wall is left out: a balcony, a porch or a terrace slab outside that wall. A wall is external when its `IsExternal` property says so. If the property is missing, the wall does not divide the plate.
4. If the floor still falls into separate pieces, use the largest. If two pieces have the same area to 0.01 m², use the one whose centre (centroid) has the smaller x coordinate; if that is the same too, the smaller y coordinate.
5. Where you would draw the plate differently in practice, measure it as defined here and start the row's note with `PRACTICE:` (see "When the defined value is not the one you would use").

## The values, in plain words

All lengths in metres, areas in square metres, angles in degrees.

| Parameter | What to measure |
|---|---|
| `building.height` | From the top of the lowest floor slab (ground floor or base slab) to the highest point of any slab or roof. |
| `building.storey_count` | Storeys that contain at least one floor slab (stair landings and roof slabs do not count; a roof slab is a slab typed ROOF, a part of a roof, or a slab with no type whose top surface slopes by more than 5 degrees over most of its area). |
| `building.footprint.length`, `.width` | Lay all floor-slab outlines on top of each other. Draw the smallest rectangle, at any angle, that encloses them. Its long and short sides. |
| `building.footprint.rotation` | The direction of that rectangle's long side, as a compass bearing from true north, 0 to 180 degrees. |
| `project.true_north.angle` | The angle from the project's Y axis to true north, anticlockwise positive. Write `0` if the model has no true north, and say so in the note. |
| `site.latitude`, `.longitude` | The site's reference latitude and longitude in decimal degrees (north and east positive). |
| `site.elevation` | The site's reference elevation. |
| `storey.elevation` | The storey's elevation as stated in the model. |
| `storey.floor_to_floor` | The next storey's elevation minus this one. For the top storey: the highest point of any roof or slab minus this storey's elevation. |
| `slab.gross_area` | The area inside the outer edge of the storey's floor plate (see "The floor plate" above), without subtracting openings. |
| `slab.area` | The same, minus the openings that lie inside the outline (stair and shaft openings). Ignore slivers between slabs that are smaller than 0.01 m² or narrower than 5 mm: they are not openings. |
| `slab.holes.count`, `.area` | Number of such openings and their total area. |
| `slab.length`, `.width` | The smallest rectangle, at any angle, around the outline of the storey's floor plate: long side and short side. |
| `slab.thickness` | The thickness of the floor slabs that covers most of the floor plate's area. Leave out floor slabs whose top surface slopes by more than 1 degree over most of their area (ramps). If no flat floor slab is left, or the sloped ones could change the answer, write `null`. |
| `facade.segment` | One row per straight edge of the outline of the storey's floor plate. `x1,y1` start, `x2,y2` end, walking anticlockwise seen from above; `value` = its length. Ignore edges shorter than 2 cm. |
| `facade.azimuth` | For the same edge: the compass bearing (0 to 360, clockwise from true north) of the direction pointing **out of** the building, square to the edge. |
| `facade.height` | For the same edge: the storey's floor-to-floor height. |
| `facade.opening_height` | For the same edge: the clear height of the opening, from the top of this storey's floor slab to the underside of the slab or roof above it, measured about 0.25 m inside the façade. |
| `facade.plane` | One row per façade plane: a vertical plane that holds the façade segments of one or more storeys (same direction, in line within 10 mm). `x1,y1` and `x2,y2` = the first and last point of the plane in plan, walking anticlockwise; `value` = its height, from the lowest floor-slab top on the plane to the highest slab top plus floor-to-floor height on it. Leave `storey` empty. |
| `facade.plane.length` | Same coordinates as the plane row: the length along the plane that is covered by façade segments (gaps not counted). |
| `facade.existing_opening` | One row per window or door in an external wall: `x1,y1` = its centre in plan; `value` = its width. |
| `facade.existing_opening.position`, `.sill`, `.height` | Same `x1,y1`: distance of its centre along the façade segment from the segment's start; sill height above this storey's floor-slab top; its height. |
| `column` | One row per column in the storey that contains it: `x1,y1` = centre of the column's plan footprint; leave `value` empty. A column that runs through several storeys is listed once, in the storey that contains it. |
| `column.base_z`, `.top_z` | Lowest and highest point of the column. |
| `column.section.0`, `.section.1` | The column's cross-section: larger side, then smaller side (for a round column: the diameter twice). |

The full technical definitions are in `docs/definitions.md`. If a value is genuinely unclear for your building, measure your best reading, explain it in the `note` column, and do not change the definition.

Do not measure totals (total façade length, total opening area, open-façade totals). The evaluator sums your own rows where your scope covers every segment involved.

## When the defined value is not the one you would use

Measure the value as defined. If it is not the value you would hand to a façade designer, start the row's `note` with `PRACTICE:` and say what you would use instead and why, for example `PRACTICE: the façade line is the outer face of the wall, 0.1 m outside the slab edge`. These notes are collected in RESULTS.md under "Definition notes from the measuring architects". They are not failures, and they help decide the definitions.

## How to read values

Use the authoring tool the model came from, or any IFC viewer that shows element properties and lets you measure with vertex snapping. For each value:

1. Snap to element corners; do not measure by eye.
2. Read storey elevations from the storey properties, not from a section view.
3. Read slab thickness from the slab's own geometry or type.
4. Give lengths to the millimetre (three decimals) and angles to a hundredth of a degree.
5. Note anything unusual in the `note` column: a slab you were unsure about, a wall that may or may not be external, a column that might be a proxy.

## After measuring

Save both files and tell the project lead. Only then may you look at the LYNX TRACE output. If you then find a mistake in your own measurement, do not silently correct it: add a new row with the corrected value and a note, and keep the original row with `note` "superseded after seeing extractor output".
