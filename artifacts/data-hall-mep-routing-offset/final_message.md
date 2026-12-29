All checks pass on the final files. The work is complete.

## Summary

**Deliverables** (all in `output/`):
- **`output/solution.py`** (33 KB) — self-contained script: rebuilds the hall from literals read off the 7 sheets, routes the 3 services, writes IFC4 to `sys.argv[1]` (default `output/model.ifc`), validates with `express_rules=True` (exits 1 on any error). Runs headless in ~3.3 s, deterministic (byte-identical across runs ignoring the header timestamp), no network, no PNG reads.
- **`output/model.ifc`** (617 KB, IFC4) — 361 products: 94 racks (26/21/20/27 per row, verified against A-601), 16 CRAHs, 4 PDUs, 8 columns, 104 sprinkler heads, 4 containment-roof segments, slab/floor, 45 service segments, 84 busway supports, 3 linked distribution systems.
- **`output/reconciliation.json`** — 24 entries: every numeric note from the sheets, how it was applied, plus a correction log vs the previously delivered model.

**Defects found in the delivered work and fixed** (decided from the primary records):
1. **Geometry fundamentally broken**: `IfcRectangleProfileDef` is centre-based but boxes were placed at min corners — every solid was displaced by half its size (access floor spanned −13500..13500); rotated furniture double-applied its translation (PDU-01 landed at x=46.8 m, outside the building).
2. **Column Y grid wrong**: A-101 right-hand dimension chain reads 7050/7200/8400 → columns at y **7050/14250/22650**, not the delivered 7200/14400/21600.
3. **PDU-04 at x0=24600 (tile AP) instead of 25200 (tile AQ19)** per A-601; all PDU y-positions corrected to front-flush per A-101 note 8 + tile rows.
4. **Tray/busway 300 mm separation** (E-101 note 6) violated on parallel lanes — re-routed: busway lanes offset 900 mm (494.5 mm Y separation), spines 394.5 mm apart in X, busway entry made perpendicular.
5. **In-aisle heads intersected the containment roof by 34.6 mm** — now 2 mm clear.
6. Junctions rebuilt as butt joints (zero same-service solid overlap); CRAH pset `Service` key no longer clobbered.

**Verified mechanically on the final files**: 0 express_rules errors; 0 clashes >2 mm (all-pairs, incl. same-service); each service one connected network reaching the (0, 12470) entry; 100 % row coverage by all three services (≥80 % required); CHW ≤2500 mm from all 16 CRAHs; 0 standoff/headroom/PDU-space violations; supports at ≤1400 mm (≤1500 limit); diagnostics present (per-head clearances, PDU–CHW 2182 mm, UF/OF length split 100 %/0 %, tier Z values, 8 drops + 16 taps).

**Stays open (documented, not fixable)**: a literal all-pairs 300 mm tray–busway separation is geometrically impossible in the 565 mm plenum (sections consume 442.3 mm → max vertical gap 251 mm); the forced perpendicular crossings at the shared entry carry a 250.3 mm vertical gap with zero overlap — recorded in `reconciliation.json`. Row origins (2000/1800/2200/1800) are the coordinator's on-tile resolution; the drawings fix them only to tile-column D.