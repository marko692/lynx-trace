# Candidates for the held-out public models P09 and P10

Addendum 2, B7: two public models are kept out of development. They are fetched only after a human picks two of the candidates below from these descriptions, their hashes are recorded, and they are not opened, extracted or viewed until `lynxtrace benchmark run --final` runs after the git tag `definitions-frozen` is set.

Searched on 27 November 2026, in the sources SPEC.md 9.3 already allows, reading listings and READMEs only (no model file was downloaded or opened):

- **STEP Tools** (downloads.steptools.com/docs/stpfiles/ifc/): besides P05 and P06 the listing holds no further building: a road test model (KIT, IFC4X3), a table with chairs (Autodesk) and two steel sculptures (NIST). None is a candidate.
- **buildingSMART community sample files** (github.com/buildingsmart-community/Community-Sample-Test-Files), where P07 and P08 now live. The candidates below come from there. The repository publishes contributions under CC BY 4.0.

Preference of the addendum: a non-residential frame building, exported by a tool other than ArchiCAD 18 or 20 and Revit Architecture 2011 (the only tools seen so far). Where a README does not state a fact, the table says "not stated"; nothing was guessed from the files.

| # | Model and file | Building type | Authoring tool | Schema | File size | Licence statement | Fit with the preference |
|---|---|---|---|---|---|---|---|
| C1 | **Example project location**: `IFC 4.0.2.1 (IFC 4)/Example project location/example project location.ifc` | Sports hall in Amersfoort, the Netherlands (README) | Revit 2020, "standard RV MVD settings" (README) | IFC4 | 2.82 MB | No folder-specific licence; the repository publishes contributions under CC BY 4.0 | Non-residential; a newer Revit than the 2011 export seen so far; frame not stated |
| C2 | **Medical-Dental Clinic, architectural model**: `IFC 2.3.0.1 (IFC 2x3)/Medical-Dental Clinic/Clinic_Architectural.ifc` | Two-storey clinic with medical, dental, paediatric and imaging suites (README) | Not stated | IFC2X3 | 12.4 MB | CC BY 4.0, attribution "BSI (2020)" (README) | Non-residential; a separate structural model exists (C3), so a frame is likely but not stated; same publication series as P07, whose tool was Revit Architecture 2011, so the tool may be the same |
| C3 | **Medical-Dental Clinic, structural model**: `IFC 2.3.0.1 (IFC 2x3)/Medical-Dental Clinic/Clinic_Structural.ifc` | The same clinic, structural discipline | Not stated | IFC2X3 | 18.2 MB (Git LFS) | As C2 | Structural model: slabs and columns of a frame are likely; façade information may be thin; tool as C2 |
| C4 | **Esplanades, architectural model**: `IFC 2.3.0.1 (IFC 2x3)/Esplanades/1807_EP_AR_v18.ifc` | Not stated ("example model from Estonia", with a sheet of modelling requirements) | Not stated | IFC2X3 | 11.5 MB | CC BY 4.0, (c) Esplan (README) | Unknown type and tool; a different country and office than all models so far |
| C5 | **Molio**: `IFC 2.3.0.1 (IFC 2x3)/Molio/Molio_with_URIs.ifc` | Not stated; the folder is an IDS (information delivery specification) example with a video | Not stated | IFC2X3 | 70.5 MB | No README; repository CC BY 4.0 | Lower priority: a demonstration file for IDS, not documented as a building sample |

Not a candidate without a question first: the **SDK - S1** folder (the Sixty5 project at Strijp-S) keeps its building models on Trimble Connect, a host outside the allowed sources (rule R11). The STEP Tools page also points to the Open IFC Model Repository (University of Auckland) and the buildingSMART IFC examples; searching those also needs a question first.

## What happens next

1. A human picks two candidates (for example C1 and C2 for two building types and two export generations) and writes the choice and the date here.
2. They are fetched into `benchmark/public_heldout/` (git-ignored) with `python tools/fetch_public_models.py --heldout`, which records their SHA-256 in `SOURCES.md` without opening them.
3. Architects measure them blind from the pack (`lynxtrace benchmark pack`).
4. After the tag `definitions-frozen`, `lynxtrace benchmark run --final` extracts them once and logs the run in `results/HELDOUT_LOG.md`.

Choice (27 November 2026, by the project lead): **C1 as P09** (sports hall, IFC4, Revit 2020) and **C2 as P10** (clinic, architectural model, IFC2X3). Fetched with hashes only; see `SOURCES.md`.
