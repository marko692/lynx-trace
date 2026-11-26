# Public test models (class P)

Downloaded by `tools/fetch_public_models.py`. The IFC files are not committed (this folder is git-ignored except for this file and README.md).

No ground truth exists for these models yet. A human architect measures it blind, following `docs/ground-truth-protocol.md` (rule R6). Until then no accuracy is claimed for them.

| ID | Model | Schema | File | Bytes | SHA-256 | Downloaded | Licence |
|---|---|---|---|---|---|---|---|
| P05 | KIT FZK-Haus (AC20-FZK-Haus.ifc) | IFC4 | not downloaded | | | | no licence stated (the STEP Tools listing describes them as sample files for use with IFC applications; origin Karlsruhe Institute of Technology, KIT) |
| P06 | KIT Institute (AC20-Institute-Var-2.ifc) | IFC4 | not downloaded | | | | no licence stated (as P05) |
| P07 | Duplex Apartment, architecture model (Duplex_A_20110907.ifc) | IFC2X3 | not downloaded | | | | Creative Commons Attribution 4.0 (CC BY 4.0), stated in the folder README; attribution: BSI (2020) "Duplex Apartment Test Files", buildingSMART International |
| P08 | Schependomlaan design model (Design model IFC/IFC Schependomlaan.ifc) | IFC2X3 | not downloaded | | | | dataset README: all data owners have given permission to use the data for scientific and academic purposes; repository contributions are published under CC BY 4.0 |

## Download addresses

- **P05**: https://downloads.steptools.com/docs/stpfiles/ifc/AC20-FZK-Haus.ifc  
  Source page: https://downloads.steptools.com/docs/stpfiles/ifc/
- **P06**: https://downloads.steptools.com/docs/stpfiles/ifc/AC20-Institute-Var-2.ifc  
  Source page: https://downloads.steptools.com/docs/stpfiles/ifc/
- **P07**: https://media.githubusercontent.com/media/buildingsmart-community/Community-Sample-Test-Files/main/IFC%202.3.0.1%20(IFC%202x3)/Duplex%20Apartment/Duplex_A_20110907.ifc  
  Source page: https://github.com/buildingsmart-community/Community-Sample-Test-Files/tree/main/IFC%202.3.0.1%20(IFC%202x3)/Duplex%20Apartment
  Note: The page named in the specification (https://www.wbdg.org/node/9165) returned 404 Page Not Found on 26 Nov 2026 and the WBDG site search found no Duplex files. The buildingSMART community repository states that these files were hosted by the US National Institute of Building Sciences from 2009 to 2020 and are republished there. Same file name. A human should confirm this provenance (QUESTIONS.md Q35).
- **P08**: https://media.githubusercontent.com/media/buildingsmart-community/Community-Sample-Test-Files/main/IFC%202.3.0.1%20(IFC%202x3)/Schependomlaan/Design%20model%20IFC/IFC%20Schependomlaan.ifc  
  Source page: https://github.com/buildingsmart-community/Community-Sample-Test-Files/tree/main/IFC%202.3.0.1%20(IFC%202x3)/Schependomlaan
  Note: The repository named in the specification (github.com/openBIMstandards/DataSetSchependomlaan) now holds only a README saying the dataset moved to the buildingSMART sample-files repository, which in turn moved user-contributed files to buildingsmart-community/Community-Sample-Test-Files. The file is stored with Git LFS, so it is fetched from media.githubusercontent.com.
