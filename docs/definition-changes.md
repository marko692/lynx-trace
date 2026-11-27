# Definition changes

Every change to a definition is recorded here with its date, reason, evidence and the models it affects. After a human sets the git tag `definitions-frozen`, no definition changes without an entry here, and every affected result is relabelled (addendum 2, B7).

## 27 November 2026 (addendum 2, before `definitions-frozen`; no ground truth existed)

These changes were made after inspecting extractor output on P05 to P08. Those four models are therefore development models, not an untouched test set.

### B1. Floor slabs and roof slabs

- **Before:** every IfcSlab of a storey except LANDING entered the storey's slab values (Q12, decided on 26 November to keep).
- **After:** only floor slabs enter them. Roof slabs (typed ROOF, or parts of an IfcRoof) are listed under `roof_slabs`, still set Z_top and the top floor-to-floor, and still count as the slab above. A storey with only roof slabs has `null` slab values and does not count in `storey_count`. A clear height under an inclined element is at most medium confidence.
- **Reason:** a pitched roof inside an attic storey made that storey's outline, area and "thickness" describe the roof, not the floor plate, and blanked its clear heights. Blind measurement by the same definition could not have revealed this.
- **Evidence:** P05 storey 2 reported 13.000 by 11.000 m, 143.00 m², thickness 3.406 m and four `null` clear heights; the model holds one FLOOR slab of 11.8 by 9.8 m, 0.2 m thick, and two ROOF slabs spanning 13 by 11 m. P06 "Dachgeschoss" holds 21 ROOF slabs and P08 storey 5 holds 44.
- **Affects:** P05, P06, P08 (storeys holding roof slabs); synthetic fixtures S5_roof_slabs and its variants (new). No earlier synthetic fixture holds a roof slab.

### B3. Holes too small to be openings

- **Before:** every interior ring of the floor plate counted as a hole.
- **After:** rings below 0.01 m² or narrower than 5 mm are filled into the net area, not counted, and listed in a `HOLE_IGNORED` warning.
- **Reason:** gaps between slabs can leave slivers that are not openings (Q39).
- **Evidence:** P07 "Level 1" reported one hole of 0.00 m², a sliver 56 mm long and 0.43 mm wide.
- **Affects:** P07, and any model whose slabs leave slivers; synthetic fixture S6_split_slabs (N2).

### B2. One floor plate from several slabs

- **Before:** the storey outline was the largest polygon of the plain union of its slabs; the others were listed as bare rings.
- **After:** joints up to 0.05 m are closed; gaps up to 0.60 m are closed where walls cover at least 80 % of them and external walls make up at most half; the largest polygon is the floor plate. `slab.joined` reports the bridges; `outlines_other` items say why each polygon was not joined.
- **Reason:** precast joints and slabs modelled room by room left the outline covering only part of a storey.
- **Evidence:** P07 "Level 1": ten FLOOR slabs in four polygons of 64.91, 64.78, 25.42 and 25.42 m², 0.417 to 0.492 m apart; the outline covered one of the two dwellings. P08 "02 tweede verdieping": ten polygons with gaps of 0.010, 0.069 to 0.082 and 0.19 to 0.20 m, adding up to 338 m² against an outline of 235.59 m².
- **Thresholds:** 0.05 m, 0.60 m and 80 % are conventions, set after looking at P07 and P08.
- **Affects:** P07, P08 and any model whose floor slabs do not touch; synthetic fixtures S6_split_slabs and its two variants (new). The earlier synthetic fixtures are unchanged: their slabs touch or overlap.
