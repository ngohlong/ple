All deliverables are complete and verified. Summary:

## Delivered

**Final archive:** `/filesystem/final_batch4__electrical_task12_conveyance_study__blind/output/submission.zip` (recorded in `/tmp/ple-takeoff-f91e132913caf533/delivery.path`), containing at zip root:
- `conveyance_study.xlsx` — all 11 template sheets with exact template headers (Items, Segments, Structures, Pulls, Alternatives, Takeoff, LaborRates, EquipmentRates, Markups, Register, Findings). Live formulas: Alternatives `direct_cost_usd` → `cost_per_lf_usd` all reference Markups cells (JOOH 9.5%, HOOH 4.5%, weighted profit 7.8027%, bond effective rate 1.1873%, escalation 1.019388, contingency 5%, SIOH 5.7%); LaborRates `loaded_rate_usd = D*(1+F/100)+E`.
- `conveyance_study_report.md` / `.docx` / `.pdf` — method, per-item design basis, alternatives matrix, cost roll-up, findings/assumptions.

**Study results (34 alternatives priced; 7 recommended):**
| Item | Type | Cable | Len (ft) | Total ($) | $/ft |
|---|---|---|---|---|---|
| C01 | CEDB | 500 kcmil ×2 | 831.2 | 464,834 | 559.25 |
| C02 | CEDB | 500 kcmil ×2 | 1054.8 | 618,134 | 586.05 |
| C03 | CEDB | 350 kcmil ×1 | 501.9 | 125,987 | 251.02 |
| C04 | CEDB | 250 kcmil ×1 | 1168.4 | 341,761 | 292.50 |
| C05 | RMC | 250 kcmil ×1 | 381.1 | 108,556 | 284.85 |
| C06 | CEDB | 250 kcmil ×1 | 1657.4 | 368,502 | 222.34 |
| C07 | CEDB | 250 kcmil ×1 | 678.0 | 216,966 | 320.01 |

CEDB is the only admissible type for the six site items (IEDS 4.2, UFC 3-550-01 3-11.2/3-11.3/3-11.4, IEDS 4.1 overhead ban); RMC is the only admissible C05 type (TRAY-LD fails UFC 3-520-01 Table 3-1, TRAY-EN fails 18-in headroom vs A-501, EMT fails TD-15AL-133 jam/fill rules). All non-permitted types are still priced per RFI-04.

**Audit scratch files** (in `/tmp/ple-takeoff-f91e132913caf533/`): `evidence.csv` (21 manhole devices, C-101 coordinates), `catalog.csv` (MH-PRECAST @ $18,450.75 normalized from quote Q-2608-114), `bom.csv` (derived by reopening the zip's Takeoff sheet). `audit_takeoff.py` reports **0 issues**.

**Key corrections vs. the prior provisional engine** (documented in Register/Findings): labor burdens recomputed from WD CA20260022 Mod 2 WC classes (20.39/15.77/19.0%), EP Table 2-2 fuel adjustment (×1.9381 diesel / ×2.0562 gasoline), escalation from UFS 3-701-01 Table 4-2 anchors, PPI series WPU102603 (494.096/482.612), direct-burial table column fix, trench bottom width = envelope + 6 in/side, RFP 3.7 sand/backfill/exact circuit-foot conventions, surety graduated bond with +3% for 15-month duration, ACF excluded per UFS 3-701-01 4-1.1 (flagged as finding F-010 against the government template).

**Unresolved findings carried in the workbook (F-001…F-011):** SWBP 1000→600 override, W-12 72″ vs 56″ label, superseded Rev C settings / IEDS Rev 2 / Amd 0001 / WD Mod 5 draft, UFS 2030 factor artifact, PPI series confusion, fuel invoice vs EP Appendix B, ACF on government template, COR-1D/MR-2 headroom conflict. One modeling assumption noted: UFC 3-740-05 period-of-performance weight taken as proportional (15/24 × 0.12 = 0.075).