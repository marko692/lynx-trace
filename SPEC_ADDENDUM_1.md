# LYNX TRACE v0.1: addendum 1 to SPEC.md (façade openings and façade planes)

Apply this on top of SPEC.md. Where the two differ, this addendum wins. Every hard rule of SPEC.md section 3 still applies.

## Why

The call text has now been read in the original. Challenge 1 asks for "the total length and width of the open façade" and names "opening dimensions" and "floor heights" among the required inputs. SPEC.md 7.4 returns façade segments with a length and a floor-to-floor height. That does not state the opening explicitly, and it does not describe a façade as one plane across storeys.

## A1. Façade opening per segment (Must)

Add an `opening` object to every façade segment of every storey.

- `length`: the segment length, which is the slab-edge run available to the façade.
- `clear_height`: the underside of the slab above, minus the top of this storey's slab. Find the slab above by sampling the segment at its midpoint and its quarter points, 0.25 m inside the outline, and taking the lowest slab underside above this storey's slab top. If no slab lies above, return `null` with a reason.
- `floor_to_floor`: the same value as the segment's `height`.
- `area`: `length` times `clear_height`.
- `evidence`: the GlobalIds of the lower and the upper slab.

Add per storey, as value objects: `facade.total_length` (the sum of segment lengths) and `facade.total_opening_area`.

## A2. Façade planes (Must)

Add `facade_planes` at building level. A façade plane groups the segments of all storeys that lie on the same vertical plane: direction within 0.1 degrees and perpendicular offset within 10 mm.

Each plane has:

- `origin`, `direction` (unit vector in plan), `normal` and `azimuth`.
- `length`: the extent of the union of its segments along `direction`.
- `height`: the highest value of slab top plus floor-to-floor among its segments, minus the lowest slab top among them.
- `storey_levels`: the slab-top Z of each member storey.
- `segments`: references to the member segments by storey index and segment index.
- `columns_along`: for every column within 1.0 m of the plane in plan, its distance along `direction` from `origin` and its GlobalId, sorted by distance.
- `method`, `evidence` (the union of the members' evidence) and `confidence` (the lowest among the members).

Add at building level, as value objects: `building.open_facade.total_length` (the sum of plane lengths) and `building.open_facade.total_area`.

Should, after every Must passes: `bays`, the distances between consecutive entries of `columns_along`.

## A3. Existing openings (Should, after M7)

Where the model has external walls with IfcWindow or IfcDoor elements, add `existing_openings` to the façade segment: position along the segment, sill height, width, height and GlobalId, taken from the element's geometry. Do not start this before every Must passes.

## A4. Fixtures, ground truth, evaluation, reader

- **Fixtures.** The generator writes analytical ground truth for clear heights (floor to floor minus the thickness of the slab above) and for façade planes (length and height). Add a variant `setback` to S4: the top two storeys are set back on one side, so one plane has shorter segments on those storeys.
- **Ground-truth CSV.** Two new parameter names. `facade.opening_height` carries the storey, the segment's plan coordinates and the clear height as value. `facade.plane` carries the plan extent of the plane as coordinates and its height as value.
- **Evaluation.** Match planes by the midpoint of their plan extent, within 0.5 m. Include both new parameters in deviation and completeness.
- **Documents.** Add both definitions to `docs/definitions.md` and `docs/ground-truth-protocol.md`.
- **Grasshopper reader.** Draw one surface per façade plane, with its storey lines and column axes. Generate panels per plane. Keep the per-segment output available.
- **Schema and tests.** Extend both. The invariance tests cover the new values.

## A5. Wording

In README and documents use the call's own terms where they apply: "open façade", "opening dimensions" and "floor heights".

## A6. Open question to record

Add this to `QUESTIONS.md`: the call's "total length and width of the open façade" is read here as the length and height of each façade plane, together with the overall length and width of the building. This reading has to be confirmed with the AMALTEA mentor in month 1.
