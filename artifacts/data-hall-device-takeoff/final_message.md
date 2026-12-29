All deliverables are complete, verified, and internally consistent.

## Delivered

**`/filesystem/final_batch4__electrical_task17_ec_0205_d100__blind/output/submission.zip`** (opens clean, contains all five named files):
- `takeoff.csv` — 17 type marks; R1 48, R2 8, R3 7, R4 6, R5 16, R6 4, R7 6, J1 38, P1 7, F1 8, F2 8, F3 2, F4 6, F5 26, F6 0, R8 0, D1 27
- `locations.csv` — per (sheet, type, bay, condition); per-(sheet,type) totals reconcile exactly with takeoff
- `bom.csv` — 30 attribution rows + 18 PURCHASE/(STOCK) rows; basket total **$13,278.13**; purchases = required +5% rounded up to whole cartons
- `register.csv` — 17 rows covering all 23 clause families (C1–C9, E-01…E-22) with document/clause/value/how
- `basis.md` — conventions with clauses, sheets per type, governing issue (rev 2 + ADD-02), unresolved symbols, condition split, assemblies, carton/spare method

**Check files** in `/tmp/ple-takeoff-5a7ba026c4cfae86/`: `evidence.csv` (445 instance rows), `catalog.csv` (18 band rates), `bom.csv` (reopened from the zip) — `audit_takeoff.py` returns **0 issues**, exit 0. `delivery.path` records the zip's absolute path.

## Key judgments (documented in basis.md)
- ADD-02 applied at the only rev-2 cloud on E-201: 4 R1 deleted, 2 R2 added at the southernmost positions; match-line gray references excluded.
- Keyed-note censuses: F1=8 (4 bays/wall on 7200 mm structural grid, A-101), R5 +12 (in-row CRAHs, A-601), R7=6 (PDUs), F2 +4 (egress doors D-01/02/04/05).
- Enlarged E-231/232/233 devices counted once; the 4 R5 drawn on E-201 kept as sole depiction.
- Unresolved (no quantity): square-with-diamond symbol at E-232 bay BO9 and E-233 bay BO12.
- Catalogue gaps stated, no lines invented: no while-in-use hood (DAMP), no quadraplex device (R2 = 2×DEV-DUP-20).