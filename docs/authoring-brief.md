# Authoring brief for the authored models A01 to A04

This brief is for the architects who model the four authored buildings. Their IFC exports are the test material for LYNX TRACE, so they must look like real project files, not like files prepared for a test.

## How to model

- **Model as you would for a client.** Use your normal templates, families, wall types and slab types. Do not simplify anything for the extractor, and do not tidy up the model more than you would for a real project.
- **Export with your tool's default IFC export.** Do not tune export settings for LYNX TRACE. Record what you used.
- **Do not look at LYNX TRACE output** while modelling.
- **Whoever models a building does not measure it.** The ground truth is measured by another architect, blind (`ground-truth-protocol.md`).

## The four buildings

| ID | Building | Requirements |
|---|---|---|
| A01 | Single-storey rectangle | External walls, a floor slab, a roof. |
| A02 | Multi-storey rectangle with a column grid | A **frame building**: slabs, columns and cores. Export the same design from **two different tools** (`A02_<tool>.ifc`). |
| A03 | L-shaped multi-storey | The **roof modelled the way your tool does it by default**. One **balcony or terrace slab** (here or in A04). |
| A04 | Multi-storey with non-orthogonal façade planes | A **frame building**: slabs, columns and cores. |

## What to record in `<ID>.meta.json` (in `benchmark/ground_truth/authored/`)

- `tool`: authoring tool and version, for example `Revit 2025.3` or `Archicad 28 (build 4001)`.
- `notes`: the IFC export setting or translator name, the model view definition (for example IFC4 Reference View or IFC2x3 Coordination View 2.0), and anything you modelled unusually.
- The person who modelled the building, so that someone else measures it.

## File names

`<ID>_<tool>.ifc`, for example `A01_revit2025.ifc`, `A02_revit2025.ifc` and `A02_archicad28.ifc` (see `benchmark/authored/README.md`).
