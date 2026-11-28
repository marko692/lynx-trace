# Confidence rules

Every computed value carries one of three confidence levels. The triggers are fixed; they are implemented in `src/lynxtrace/confidence.py` and applied in each module. When several triggers apply, the lowest level wins.

## The three levels

| Level | Meaning |
|---|---|
| **high** | Computed from the geometry of elements with the expected IFC class, and any available cross-check agrees. |
| **medium** | Computed, but a class or type was inferred by rule, an attribute was missing and replaced from geometry, or no cross-check was available where one is defined. |
| **low** | An assumption was used, a cross-check disagrees, or the geometry had to be repaired. |

## Triggers, value by value

| Value | Trigger | Level |
|---|---|---|
| `project.true_north` | TrueNorth absent; project +Y assumed | low |
| any façade `azimuth`, `footprint.rotation` | true north was assumed | low |
| `footprint.rotation` | rectangle sides differ by less than 1 mm (axis ambiguous) | low |
| `storey.elevation` | Elevation attribute empty; placement Z used | medium |
| top storey `floor_to_floor` | Elevation attribute disagrees with the storey placement | low |
| `building.height` | Z_base taken from an untyped slab (no FLOOR or BASESLAB slab) | medium |
| slab `outline`, `length`, `width`, `holes` | a slab of the storey has no type or NOTDEFINED | medium |
| slab `thickness`, `area`, `gross_area` | a slab has no `Qto_SlabBaseQuantities` (IFC4) or no element quantity with `NominalWidth`, `GrossArea` and `NetArea` (IFC2X3, Q13) | medium |
| all slab values of a storey | a slab of the storey with no type was treated as a roof slab because its top surface is inclined (`SLAB_INFERRED_ROOF`, Q75) | medium |
| slab `thickness` | floor slabs with an inclined top surface were left out and cannot change the result (`SLAB_INCLINED`, Q76) | medium |
| existing opening | a window or door with no host-wall relationship attached by its position (`attached_by: geometry`, Q78) | medium |
| slab `thickness` | quantity-set thickness differs by more than 10 mm | low |
| slab `area`, `gross_area` | quantity-set area differs by more than 1 % | low |
| slab values | restoring the original vertices would make the outline invalid; the snapped outline is used | low |
| façade segment | supported by a wall without an IsExternal property | medium |
| opening `clear_height` | the element above a sample is inclined by more than 1 degree | medium |
| slab plate values (outline and all derived) | floor slabs joined across a wall gap (`slabs_joined_across_wall`) | medium |
| slab plate values (outline and all derived, including the storey's façade segments) | another group of floor slabs has at least 90 % of the floor plate's area (`PLATE_NOT_UNIQUE`, addendum 3, C2) | low |
| slab plate values | joined across a wall that has no IsExternal property (`ambiguous`) | low |
| façade segment | inherits the lowest of: slab outline, floor-to-floor, true north | |
| column | reported by the proxy rule (IfcBuildingElementProxy or IfcMember) | medium |
| column | lean could not be measured | medium |
| site and map values | as written in the file | high |
| map conversion | a field is absent (left null) | medium |

## What confidence is not

Confidence describes how a value was obtained. It is not a measured accuracy. Accuracy on real models is only known once human ground truth exists for the authored and public models (rule R10).
