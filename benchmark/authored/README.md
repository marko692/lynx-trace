# Authored models (class A)

Architects add four models here, modelled in real authoring tools and exported to IFC (spec 9.2). Nothing in this folder is produced by LYNX TRACE.

| ID | Building | Export |
|---|---|---|
| A01 | Single-storey rectangle | one tool |
| A02 | Multi-storey rectangle with a column grid | the same design exported from **two** tools |
| A03 | L-shaped multi-storey | one tool |
| A04 | Multi-storey with non-orthogonal façade planes | one tool |

## Naming convention

`<ID>_<tool>.ifc`, all in lower case except the ID, no spaces. The tool part names the authoring tool and its version.

- `A01_revit2025.ifc`
- `A02_revit2025.ifc` and `A02_archicad28.ifc` (the two exports of one design)
- `A03_archicad28.ifc`
- `A04_vectorworks2025.ifc`

`lynxtrace benchmark run` extracts every `.ifc` file here, evaluates it against `benchmark/ground_truth/authored/<ID>.csv` (one ground truth per building, shared by both A02 exports) and, for A02, writes `results/compare/A02.md` with the differences between the two exports.

## Ground truth

The templates `benchmark/ground_truth/authored/A01.csv` to `A04.csv` are empty on purpose. An architect fills them in, measuring in the authoring tool or an IFC viewer **without looking at any LYNX TRACE output first** (rule R6). The procedure is in `docs/ground-truth-protocol.md`. Fill in the `.meta.json` file beside each CSV as well: who measured, when, with which tool, and the SHA-256 of the IFC file measured.
