Done. The corrected disposition is delivered at **`/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx`** (rev A, dated 10/10/2025, letterhead, reviewer Falk PE #42798 / stamp Selby PE #48213 blocks, stamp-boundary language per SOW §4/§10, SI throughout with the required precisions).

**Decisions where the two sides differed — resolved from primary records:**
- **writeInterval = 0.0461 s, not 0.0462 s.** The independent derivation rounded T/25 = 0.046188 s *up* to 0.0462 s, which yields 24.99 samples/period at the exact period T = 1.1547005 s — below the rev 4 §4 floor of ≥25. 0.0461 s gives 25.05. The delivered value stands; only the derivation text was tightened. All other binding values reconfirmed by script: f = 0.87 Hz, T = 1.15 s (0.41 % agreement with the attempt-3 plateau), endTime 31.09 s, maxDeltaT 0.01 s per the firm reference dictionary, rate 6.96 sim-s/h, 4 h 28 min/case.

**Defects found in the delivered note and corrected:**
- Matrix figure stated as "6 × 4 h 28 min = 26 h 49 min" — internally inconsistent (that product is 26 h 48 min). Restated as 186.54 s ÷ 6.9565 s/h = 26.82 h = **26 h 49 min** from the unrounded rate.
- "Two orders of magnitude short" of the 25-sample floor → actually 21.7×; corrected to "more than 20×".
- Nine off-by-one internal section cross-references (mesh, carry-forward, cost, attempt-3, assumptions) corrected.
- endTime/writeInterval basis cells clarified (20 × 1.1547 s = 23.09 s; T/25 = 0.046188 s).

**Findings added that the note omitted (each sourced):**
- **NC-6:** tie–concrete interface refined to 0.03125 m against 0.0625 m bulk wall mesh = factor 2.0, short of rev 4 §6's ≥4× (mesh log L6/L7 levels); must be fixed or the "bulk = 0.125 m" reading recorded in the setup memo.
- **Record conflicts named plainly:** export (rhoSimpleFoam/kOmegaSST/no combustion/radiation) vs run log (fireFoam/kEpsilon/EDC/fvDOM-32-rays); delivered endTime 2000 vs run stopping at 800.
- **Missing records:** no case-setup memo (rev 4 §2/§5; peer-checklist items 2, 3, 5 open; SOW §4 item 2 due 10/20/2025); no core count recorded for the study fine grid (96/192 stated for coarse/medium only) — the sole cost-rate source.
- **D\* recomputed:** 3.74 m / D\*/dx = 7.49 (−0.5 % vs recorded 3.76/7.52) — in band either way; recorded value stands as figure of record.
- **No time-step-independence evidence** anywhere in the record; stated as a named gap.

**Stays open (for others to settle, flagged in the note):** revD disposition needs an executed change order (SOW §8; none in the CO log); setup memo (SGS choice, regime record, tie-factor resolution) before any fourth attempt — which this note does not authorize; Pope confirmation post-solve on the production mesh; cost figures remain directional estimates until the authorized run re-establishes the rate on the production mesh; validation-language questions (Rennert's 129-min revision, "validated" phrasing) sit outside this note's scope but are barred by Validation Procedure rev 2 §6 until lab reissue.