## Delivered

**`output/solution.py`** (755 lines, self-contained, deterministic, ~3s runtime) builds the complete IFC4 coordination model and writes three files next to itself:

- **`output/model.ifc`** — 367 products: 94 racks, 8 columns, 16 CRAHs, 4 PDUs, access floor, split-panel cold-aisle containment, 101 sprinkler heads, plus the three MEP networks (tray CT-1, busway BW-1, chilled water CHW-1 supply/return) with drops, taps, and 71 busway/tray supports
- **`output/reconciliation.json`** — 15 drawing-note reconciliation entries + diagnostics (sprinkler clearances, tray-busway separation, length split, tier bands, clash count)
- **`output/validation.json`** — empty (0 errors) under `express_rules=True`

### Key engineering decision
Overhead routing is **physically impossible**: deflector at +3025 with 460mm standoff gives a keep-clear plane at +2565, below the 2600mm minimum clear height (A-602 confirms "no overhead pathway zone"). All services route through the **under-floor plenum** (z −600..−55) in three tiers: tray top −60, busway top −230, CHW pair centreline −480 (25mm insulation counted).

### The tray-busway 300mm problem
Two parallel N-S spines with E-W spurs inevitably make one family cross the other. Solution: the busway leaves the west entry heading **north, east over the top of the tray spine (y=23900), then south along x=23000** (east of every tray spur end), tapping each row from the east. Tray spurs run east from x=900; busway spurs run west from x=23000 — they never meet. The only sub-300mm proximity is the shared wall entry point (documented as a necessary exception in reconciliation.json).

### All gates pass
| Check | Result |
|---|---|
| Schema (express_rules=True) | 0 errors |
| Hard clashes (>2mm) | 0 |
| Connectivity (tray/bus/CHW) | all connected |
| Row coverage ≥80% ×3 services | all rows pass |
| CRAH within 2500 of CHW | 0mm worst |
| 2600mm headroom | 0 intrusions |
| Sprinkler 460mm standoff | 3085mm min |
| No CHW above PDUs | pass |
| Tray-busway 300mm | pass (entry exception documented) |
| Deterministic | byte-identical except timestamp |