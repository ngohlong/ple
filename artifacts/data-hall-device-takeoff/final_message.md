The takeoff/locations cross-check passed (the earlier `False` was a script artifact — the cell-level comparison shows zero differences). The delivery is complete and verified.

## Delivered

**Final archive:** `/filesystem/final_batch4__electrical_task17_ec_0205_d100__blind/output/submission.zip` — opens clean, contains the five named deliverables (all also present unpacked alongside in `output/`):
- **takeoff.csv** — 18 E-001 type marks: J1=31, D1=25, R5=24, R1=21, F1=10, R7=6, F4=6, R4=4, P1=3, R2=2, R6=2, F3=2, F2=1, R3/R8/F5/F6=0
- **locations.csv** — 111 rows, per-(sheet, mark, bay, condition); totals reconcile exactly with takeoff
- **bom.csv** — 35 ATTRIBUTION + 16 PURCHASE rows; every extended = qty × unit_price cent-exact; **basket total $8,809.16**
- **register.csv** — rows for E-01…E-22 incl. E-04b, no blank cells
- **basis.md** — conventions C1–C8, sheets counted, governing issue (Rev 2 2026-07-27 + postdating ADD-02), unresolved symbols (none; annotation clusters documented), condition split, assemblies with permitting clauses, spare/carton method, basket total

**Check/scratch files** (outside deliverables, in `/tmp/ple-takeoff-f549eb4b4ee7a9ca/`): `evidence.csv` (291 unique instances, one stable ID per catalog-item instance), `catalog.csv` (16 earned-band prices), `bom.csv` (reopened from the packaged zip), `delivery.path`, plus generators in `/tmp/px/` (`emit.py`, `check_gen.py`).

**Verification:** `audit_takeoff.py` → `{"unique_devices": 291, "items_observed": 16, "issues": []}`; `coverage_check.py` → "Independent counts reconcile"; archive `testzip()` clean.

**Unresolved findings (documented in basis.md):**
1. **CRAH census 24 vs 16** — A-601 schedule reads 4 + 12 = 16, but A-101 labels CRAH A01–F04 (24 positions, incl. the ADD-01 "CRAH UNITS ADDED" rev). Counted 24 for keynote `<2>` (R5); flagged as an assumption.
2. **ADD-02 positions** — no revision cloud is locatable on the raster; the deletion/addition was applied to the south-most shown R1 pair in grid columns 1–2 on E-201 per the addendum's own wording.
3. **Catalogue gaps** — no quadraplex receptacle SKU (R2: box+ring priced, device not bought), no while-in-use hood SKU (R5 noted, no line), duct detectors are Division-23-furnished (only `INS-DUCT-DET` installation lines).
4. **DAMP = 0 / RATED-2HR = 0** — no device falls in an A-102 damp hatch; A-102 note 6 confirms no WET locations; no device sits on the P3 assembly.