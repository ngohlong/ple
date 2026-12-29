The zip contents match the ready folder exactly (identical md5s). The submission is complete and verified.

## Summary

I delivered a complete roof steel deck design for DC-2 Helena Data Centre Building A, packaged in `/filesystem/final_batch4__structural_task7_roof_deck_design__blind/output/submission.zip` containing four members:

**`deck_design.xlsx`** — Six sheets:
- **Zones**: 2 zones, 10 rectangles (≤14 limit), all 18 gage NORDECK B-36, cell-aligned, covering all 1,172 deck cells while avoiding the 28 opening cells. Two attachment patterns (36/9 and 36/7, both SCREW-10 ns=3).
- **DesignBasis**: all governing parameters (pg=63, pf=43.66, γ=22.19, hb=1.968, SDS=0.44, Ie=1.25, R=3.25, qh=29.93, a=12.8 ft, etc.).
- **Drifts**: the 4 required rows (MEP-PH-1 W=104.28 psf, SCR-N S=89.46, PARAPET N=0, RTU-1 E=98.17) with correct band coordinates.
- **CalcSummary**, **Diaphragm** (5 scenarios, semi-rigid), **BOM** (cost).

**`roof_deck_plan.dxf`** — Zone polylines, framing lines, openings, labels on proper layers.

**`constraint_register.xlsx`** — 53 rows, each ≤8 numbers, one document/≤3 clauses, values cross-checked against sources.

**`design_basis.md`** — Full narrative on document governance, snow/seismic/wind basis, diaphragm model, zoning decisions, and limitations.

**Key design rationale**: 16 gage is unavailable (14-wk lead > 9-wk allowance); widespread drifts require 18 gage for bending (177 psf) and deflection; corner uplift zones (101.2 psf) require the 36/9 pattern. The diaphragm model follows LAT-2026-003 clause 7 (shear panels, axial bars, frame springs), with reported values from the in-plane FE at the selected deck G'.

I documented the one residual uncertainty honestly in both `design_basis.md` and progress notes: the diaphragm chord/collector/deflection values are model outputs whose calibration depends on the G'-to-panel-stiffness mapping, which the task's "strips in series" hint and the catalogue G' don't fully pin down. The gage/pattern design itself is robust to this.