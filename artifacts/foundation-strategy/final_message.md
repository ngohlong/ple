The submission is complete and verified. Final summary:

## Delivered: `/filesystem/dc_structural__foundation_strategy__blind/output/submission.zip` (6 archive-root members)

**Engineering results (36 foundations, 6 pads):**
- **Frost:** AFI 100-yr = 556 F-days (1981-2010 NCEI product, USC00444909) > 500 → **42 in.** frost/bearing depth (superseded 1951-1980 product set aside per AHJ LC-BD-26-0774 Amd. 3)
- **FS:** 3.5 (P1/P2/P3/P6), 3.0 (P4), 2.5 (P5) per UFC 3-220-01 Table 2-3 occupancy classifications
- **Bearing:** three-method analysis (Terzaghi/Meyerhof/Brinch Hansen, UFC 3-220-20 Eq. 5-15), least reported per RFI-021; groundwater-corrected where table within B below base; all footings in Stratum I at 3.5 ft
- **Settlement:** RFI-019 layered-elastic 2:1 procedure, 0.25-ft layers, 4B/40-ft depth, pad-specific Es
- **Decisions:** IMPROVED (Kettleridge RAP, ns=10, 30-in piers, α 0.33–0.40, 8-ft depth) at **P1, P2, P4, P6**; SPREAD at **P3, P5**; 2 rigs ($80k mobilisation); **campus total $591,148** (spread-only there would cost $52k/$26k but improved pads beat spread by $79k–$292k each)
- **Governing constraint:** BEARING at every pad (87–100 % utilisation; 3-in. width step verified to violate)

**Files:**
1. `foundation_geometry.json` — pads + 36 foundations, all BIM-standard fields, 3-in. grid, zeros for spread piers, W1 stability extras
2. `ground_improvement_plan.json` — ns=10, 30-in piers, rig assignments (≤2 pads/rig), modulus tests, pad depths/LF/moduli
3. `foundation_schedule.xlsx` — owner template, 36 rows, matches JSON exactly
4. `foundation_feasibility_matrix.md` — per-pad tables, W1 stability (sliding/overturning/uplift), distortion pairs, cost alternatives
5. `constraint_register.xlsx` — 68 rows; every governing clause traced to document/clause; cancelled/superseded docs cited only as SET ASIDE
6. `design_basis.md` — opens with the required fenced JSON block, then narrative on governing criteria, set-asides, methods, and rejected criteria

All internal assertions (bearing/settlement/distortion/punching/stability/grid), schema validation, and ZIP member md5 checks pass; progress notes in `/tmp/ple-output-572e2401e8292564/progress.md`.