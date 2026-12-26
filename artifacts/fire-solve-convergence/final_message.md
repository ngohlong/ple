Delivered: **`/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx`** (56 KB, rev A, dated 10/10/2025, on firm letterhead with reviewer block, stamp block and stamp-boundary language).

**What the note finds and authorizes**

| Item | Finding |
|---|---|
| Plateau | Required puffing f = 1.5·D^(-1/2) = **0.87 Hz**, period **1.15 s** at D = 3.00 m; attempt 3 showed a **1.15 s** period on residuals and on probe 0 — agreement **0.41 %** |
| Steady solution | None exists — rev 4 §4: no time-invariant field that any tolerance schedule converges to. All three of the operator's routes rejected; **attempt 4 not authorized** |
| Non-conformance | Steady RANS k-epsilon carried from the DryWash aerospace template (§§3.6, 5, 7); archive bundle records a non-reacting, non-radiating aerospace freestream (26 500 Pa / 223 K / 0.4 kg/m³) |
| Authorized block | `endTime 23.10 s` (20 puffing periods; 23.00 s would be 19.92 cycles and fails SOW §3.1), `deltaT 0.0010 s`, `adjustTimeStep yes`, `maxCo 0.90`, `maxDeltaT 0.0100 s` (from the firm reference dictionary), `writeControl adjustableRunTime`, `writeInterval 0.0461 s` (largest value giving ≥25 samples/period; 0.0462 s fails at 24.99) |
| vs delivered | Seven entries differ, both values given — incl. `maxCo` and `maxDeltaT` absent entirely; delivered interval samples at 1.15 samples/period |
| Mesh | Production mesh, 11 214 862 cells, dx 0.50 m, revC geometry. Covers checkMesh quality + D*/dx = 7.52; does **not** cover Pope on this mesh, cell-count comparability, tie-interface factor, or time-step verification |
| Cost | Rate 6.96 s sim/h from the fine grid (40.00 s in 5 h 45 m) → **3 h 19 m** per case, **19 h 55 m** for the 6-case matrix — but four basis conditions fail, so the figures are placeholders only. Attempt 3 burned **6 h 41 m** = 2.01× one authorized case, excess **3 h 22 m**; only the mesh, the 1.15 s corroboration and the tolerance record survive |