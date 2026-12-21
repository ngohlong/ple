# Checking engineering deliverables against their sources

A workbook can balance even when an entire device is missing. If the evidence ledger and bill of materials omit the same device, every line extension can still be correct.

## Drawing takeoffs

A fresh Pi session counts devices from source drawings. We withhold the tally until the main session finishes its first full solution. Python checks repeated IDs, scope, prices and line extensions. When available, the separate tally provides a second check on quantities. If time permits, the agent revisits the drawings and gets one repair pass. We rerun the checks on the revision.

Both sessions use the same model and share task files. Both can miss the same symbol. A disagreement prompts a source check because multiple drawings can depict one device.

## Archive review

For supported ZIP submissions, we check that required files exist and contain data. For uniquely matched DXF and XLSX files, we compare recognized plant schedule values with workbook entries. We also recompute annual energy from scenario hours and power. A candidate must pass archive checks, preserve tracked coverage and reduce warnings before replacement.

At the [pilot revision](https://github.com/ngohlong/ple/tree/38bef463cb86ab911292b0accc467ae1aaff83cc), adding another workbook with the same suffix can make a pair ambiguous. That can hide a discrepancy. The revised checker records every uniquely matched pair before review. It rejects a candidate if any original pair becomes ambiguous or disappears. A regression case adds a second workbook while leaving the original discrepancy intact.

## Evaluation

The local pilot configuration specifies `qwen4-35b-a3b`. The synthetic omission example demonstrates a failure mode. For the 29-task comparison, use the same model, dataset revision and time budget for the Pi starter and revised harness. Report paired rewards, missing deliverables and timeouts separately. The full benchmark score remains unverified.
