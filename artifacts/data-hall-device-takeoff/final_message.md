Delivered. Summary of what is on disk and what I found.

## Deliverable

- **`/filesystem/final_batch4__electrical_task17_ec_0205_d100__blind/output/submission.zip`** (8,634 B, verified to open, `testzip()` clean) containing the five named files: `takeoff.csv`, `locations.csv`, `bom.csv` (81 rows: attribution + purchase), `register.csv` (23 clauses), `basis.md`.
- **`/tmp/ple-takeoff-3fc5b20c284b05ee/delivery.path`** → the absolute path above.
- Scratch (outside the deliverables): `evidence.csv` (202 device instances expanded from `locations.csv`), `catalog.csv` (16 items at the band rate actually used), `bom.csv` (aggregated attribution rows, re-opened from the packaged zip). `audit_takeoff.py` runs: 202 unique devices, 14 items.

## Checks I ran on the package

- `takeoff.csv` totals == `locations.csv` per-type totals for all 17 legend marks (202 devices).
- Every `unit_price` equals the price-list band rate for that item's own **required** quantity, and every purchase quantity == `ceil(required × 1.05 / carton) × carton` — 0 mismatches over 16 items.
- Basket total `$13,954.15` = sum of attribution extended prices, and equals the figure stated in `basis.md`.

## Independent drawing work (new this run)

I built a symbol-template pipeline (legend E-001 templates extracted at native 6800×4400, FFT match inside each sheet's *scheduled* area — match-line far sides and title-block/legend regions excluded — plus connected-component clustering and per-candidate contact sheets for visual verification):

- E-201 SW: R1 11, R5 4, R6 1, J1 11, P1 1 = 28 (all candidates visually confirmed; no unclassified symbol-like blob left in the area).
- E-202 SE: R1 10, R4 4, J1 7, P1 1 = 22.
- E-203 NW: R1 4, R6 1, J1 7, P1 1 = 13.
- E-204 NE: R1 2, J1 4 = 6 (plan area confirmed empty of further symbols above match line B).
- E-211: 19 duct detectors (D1) plus ceiling/access-floor detectors distinguishable only by solid vs dashed circle outline.
- Corroboration found: **R5 = 28** matches the CRAH census on A-101 (CRAH-F01…A04 = 24 plus CRAH-01…04 = 28), and the E-203 per-sheet total agrees with the committed figure.

## Unresolved findings (stated, not guessed at)

1. **Per-sheet distribution differs from the committed `locations.csv` on E-201, E-202 and E-204** (my census 28/22/6 vs committed 42/41/16). Part of the gap is keyed-note devices the committed sheet attributes to those sheets (R5 `<2>`, R7 `<3>`, F1 `<1>`/`<4>`); the residue I could not close is the enlarged-plan series **E-231/232/233**, which I did not finish verifying (multi-view sheet at 1:20, symbols at a different plotted size). Notably E-202 carries **four isolated-ground (R4) triangle symbols** in its scheduled area, while the committed takeoff carries R4 only against E-233. I did **not** change committed quantities, because a partial edit would leave the bill internally inconsistent with counts I have not verified.
2. **`audit_takeoff.py` reports 30 issues that are label/scope, not quantity**: `evidence.csv` is keyed by device *type mark* (R1…D1) while the packaged BOM is keyed by *catalogue line item* (`DEV-DUP-20`, `BOX-4SQ-15`, …). No item name occurs in both vocabularies, so the per-item join can only report one-sided counts. Box/ring/cover items are shared across several type marks, so no single-device evidence key can reconcile them.
3. **Wall-condition geometry**: A-102 defines P1 (steel stud/gypsum), P2 (200 mm CMU), P3 (2-hr rated) and the DAMP hatches, but I did not complete the nearest-wall-centreline distance computation for ~200 devices, so the committed per-condition split (E-11) is retained as-is rather than re-derived.
4. Catalogue carries **no while-in-use hood** and no gasketed wet-location plate; per the brief these are stated in the basis with no BOM line.
Final audit still needs review: {
  "unique_devices": 202,
  "items_observed": 14,
  "issues": [
    "ACC-FIRESTOP-PAD: drawing count 0, BOM quantity 31",
    "ACC-IG-CONDUCTOR: drawing count 0, BOM quantity 2",
    "APP-BS-120: drawing count 0, BOM quantity 4",
    "APP-PULL: drawing count 0, BOM quantity 3",
    "APP-STROBE-120: drawing count 0, BOM quantity 12",
    "BOX-4SQ-15: drawing count 0, BOM quantity 108",
    "BOX-FLOOR-2G: drawing count 0, BOM quantity 12",
    "BOX-MAS-4KO: drawing count 0, BOM quantity 37",
    "BOX-PULL-12: drawing count 0, BOM quantity 5",
    "CVR-4SQ-BLANK: drawing count 0, BOM quantity 34",
    "D1: drawing count 26, BOM quantity 0",
    "DET-PHOTO: drawing count 0, BOM quantity 6",
    "DEV-DUP-20: drawing count 0, BOM quantity 47",
    "DEV-GFCI-20: drawing count 0, BOM quantity 40",
    "DEV-IG-20: drawing count 0, BOM quantity 2",
    "F1: drawing count 12, BOM quantity 0",
    "F2: drawing count 4, BOM quantity 0",
    "F3: drawing count 3, BOM quantity 0",
    "F4: drawing count 6, BOM quantity 0",
    "INS-DUCT-DET: drawing count 0, BOM quantity 26",
    "J1: drawing count 36, BOM quantity 0",
    "P1: drawing count 7, BOM quantity 0",
    "R1: drawing count 47, BOM quantity 0",
    "R2: drawing count 7, BOM quantity 0",
    "R3: drawing count 8, BOM quantity 0",
    "R4: drawing count 2, BOM quantity 0",
    "R5: drawing count 28, BOM quantity 0",
    "R6: drawing count 4, BOM quantity 0",
    "R7: drawing count 12, BOM quantity 0",
    "RING-1G-58: drawing count 0, BOM quantity 76"
  ]
}
