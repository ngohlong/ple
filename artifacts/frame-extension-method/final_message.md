The submission is complete and verified. Summary of what was delivered:

## Deliverable — `/filesystem/field_eng__constructability_4d__blind/output/submission.zip`

Six files at the archive root (loose copies also in `output/`, byte-identical to the zip):

**`construction_sequence.csv`** — all 294 issued activities (42 zone-lifts × 7), issued durations, `finish = start + duration`, whole-day scheduling from day 0. Programmed by an exact resource-constrained scheduler: makespan **day 209 ≤ 250**; every issued dependency honoured plus vertical serialisation per zone (TWP-09 7.2); peaks within every site limit — crane 9.67/10 h·day, gangs 7/8, shoring yard 3594/3600 sf, scaffold face 118.9/120 ft, laydown 12/16 units, ≤1 stair-core zone shored daily. Scaffolds are erected just-in-time so the 120-ft scaffold yard doesn't clog while zones wait for soffit stock.

**`temporary_works.json`** — per zone-lift: SP-16 shores (spacing 4.0 ft at 372.6 psf, 3.5 ft at 387.6/397.6 psf; design load = corpus psf × spacing², ≤ 6000 lb rating, 16-ft extension covers the 13.83-ft requirement); **early-strike with RS-16 reshoring at 8 ft** (install at STRK start, remove at POUR finish + 28 d) — the only way the yard clears inside 250 days; SF-3 scaffolds tied at frame-lift members (13/32.5/52 ft, none beyond the 4:1 rule); duty classes heavy (E–G) / medium (occupied L2 A–C) / light; XB-1 bracing sized to max(wind 12 psf, 2% vertical); crane at closest feasible position with chart-interpolated capacity ≥ heaviest pick, 1926.1408 **Option (3)**, Table A 10 ft, demarcated radius 145 ft ≤ 155−10.

**`stability_check.csv`** / **`occupancy_report.csv`** — one row per zone-lift, all `pass`, day columns and crane totals consistent with the declared programme (independently re-simulated, 0 errors).

**`constraint_register.csv`** — 63 genuine requirements from TWP-09 rev C and the five adopted CFR documents; every clause citation checked against the shipped texts; superseded rev B, rev A baseline and the facade method statement deliberately not cited.

**`method_note.md`** — 801 words covering the governing-document hierarchy, the striking/reshoring method (with the one-day age margin), per-zone governing constraints, all applied margins, and the LivingBIM CC BY 4.0 attribution.