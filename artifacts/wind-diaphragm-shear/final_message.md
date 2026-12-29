Complete. The submission is finalized at `/filesystem/final_batch4__structural_task5_wind_diaphragm_shear__blind/output/submission.zip` — five members, all verified by reopening from the ZIP and hash-matched against the loose copies in `output/`.

**What was delivered:**

1. **`lateral_schedule.xlsx`** — 9 worksheets, zero blank cells: DeckZones (12), ChordSchedule (12), Piers (73), ShearWalls (72), Diaphragm (216), Chords (144), Drift (24), Convergence (3), Cost (4). All quantities ASD (0.6W) at mesh L2. Installed cost **$220,085 ≤ $310,000 cap** → O = 1.000.

2. **`diaphragm_plan.dxf`** — all 7 required layers, TRANSVERSE (W01) and LONGITUDINAL (W03) views labeled with those words, ASD statement on the drawing face, building grid in feet.

3. **`constraint_register.xlsx`** — 110 rows (≤150), zero blanks: seeded rows fixed for the final deck (D22-36/7-4) and chord (PL3x3/8) selections, all 26 previously-blank requirement rows filled explicitly against the real seeded text, 14 rows added for criteria not covered by the seed (ASD combination, Kz/Kzt formulas, VE-1 results, drawing requirements, etc.). No superseded-revision or other-building rows.

4. **`calculations.pdf`** — 8 pages, 8.5×11 portrait, ASD footer on every page, covering all criteria 11.1 sections: pressures (q_h = 28.75 psf), parapet cantilever transfer with lever action (R_roof = pAz/h), reactions with exact equilibrium checks, unit shears (worst zone 660/842.6 plf = 78%), chord forces (max 5.08 vs 33.8 kips), wall loads/B1/tie-downs (10 panels), design-basis summary and conflict resolutions.

5. **`design_basis.md`** — both required tables (all nine exact item names: Kzt 1.19, Ke 0.8671, q_h_psf 28.75, screen_wall_top_ft 36, asbuilt_opening_panel S14, asd_combination 0.6W, omega_d 2.35, analysis_method DIAPH-MT Q4, mesh_level L2; plus governing scenario per line), and prose resolving every document conflict (Rev 0 criteria, PC-S01 vs IFC, SJ-201 span note, A-101 Rev A/C, PC-S02 Rev 1, Hall B study, VE-1 corner-shear discrepancy).

**Key engineering results:** convergence 0.51% ≤ 5% ✓, worst deflection 0.498 in ≤ 0.55 ✓, all zones and chords pass. One design issue is flagged rather than force-fitted: **E201 exceeds its B1 base capacity (17.0 vs 14.0 kips)** at the generator-yard re-entrant corner — documented in both `design_basis.md` §6 and the calc package §6, with the note that KRS-CN 3.2 places panel redesign outside this package.