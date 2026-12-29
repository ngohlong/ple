All binding requirements verify against the delivered files, and the corrected memo passes every check. Final state confirmed.

## Summary

**Deliverable:** `output/CFDME-2025-041_validation_memo_20251010.docx` — the 13-section validation memo (Word, crossing times not trip samples, times to nearest minute, limits as they fall, every value with units, sendable-today paragraph for Bianca in §13). Reopened, re-verified against every primary record on the file server, and corrected in place; nothing else on the server was changed.

**Re-verification from primary records (all recomputed by script):**
- Run crossings from `E119_companion_sim_results.csv`: single-point (≤181 °C rise, 202.0 °C absolute) crossed at 130.94 → **131 min**; nine-TC average (≤139 °C, 160.0 °C) at 176.10 → **176 min**. Test of record: 118 / 163 min (RBFMT-25-0918 §5).
- Roll-up: **S = 131 min, D = 118 min, E = +13 min, u_val = ±9 min** (√77 = 8.77 → 9). Fails |E| ≤ 11.8 min by 1.2 min and exceeds u_val by 4 min → resolved model error, positive sign. Largest clearing prediction: S ≤ 129.8 min (129 min whole-minute; S ≤ 127 min to clear both gates). Separations 45 min test / 45 min run (45.2 interpolated); hot-spot margins ≈85 K vs 91.2 K. All confirmed.
- Assembly identity: mesh log records `OAS-WUI-01_revC.FCStd` (SHA-256, exported 10/08 16:42 with the SOW, meshed 10/09 07:14); revC dimensions match Ironwood §1.2, Red Butte §2, report §3.4/§3.5, manifest, and the OAS-WA-305mm-DW Rev A drawing (verified by reading the drawing). revD arrived 10/09 16:12 — after mesh; not in any run.
- Bianca's 129 min rejected as D per Procedure §6 (no RBFMT-25-0918-R1, no authorizing certificate, no supersession statement); transmittal recorded. Rating path (only Marla Kettering, PE #45106 via reissued report + Ironwood re-certification), stamp language, wildfire scope limits, Phase 1 implications, and checklist disposition (Item 6 closed; 2, 3, 4, 5, 7, 9, 10 open) all verified against sources. Rework not started (change-order log, budget tracker, HPC accounting all clean — 0 E119/rework entries).

**Corrections made this pass (defects in the delivered version):**
1. Notation "uₑ" (11 places) corrected to **u_val** — the form used by Validation Procedure rev 2, SOW §5/§7, and checklist Item 6.
2. Broken cross-reference in §7 ("setup record gap flagged in §10") corrected to **§11**, where the gap is actually documented.
3. Removed an unsupported claim (§3: "Its file is last-modified 10/09/2025 16:00 MST") — the FCStd files carry no such timestamp; the chronology now rests solely on the mesh-log run time (07:14 MST) and the 16:12 transmittal email.

**What stays open (documented in the memo, not resolvable from the file server):** the project-specific u_num/u_inp/u_exp tabulation required by Procedure §4 before publication (defaults used, flagged); the companion run's own setup record (only the results CSV is on file; the DWA setup export is a non-reacting template that cannot carry validation under Modeling Standard rev 4 §7); the lab's calibration certificates themselves (lab-held per RBFMT §7); and reviewer-side closure of checklist Items 2, 3, 4, 5, 7, 9, 10 — formal disposition remains Marguerite Falk's at the 11/07/2025 validation review.