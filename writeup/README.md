# Can a second drawing count catch a mistake that balances in Excel?

Working draft for the Kaggle writeup. The official comparison is pending.

A device omitted from a drawing count can disappear from every subsequent check. A bill of materials can use the correct unit prices, multiply every line correctly, and agree with its evidence ledger while still understating the cost. We reproduced that failure on a two-sheet test drawing. We then added an independent count to the engineering agent and tested whether the comparison detects the discrepancy when the reviewer sees the missing device.

![The general agent routes drawing takeoffs through a separate count, a priced deliverable, and a comparison before the final response.](architecture.svg)

## What the two passes see

The first Pi session reads the original assignment and drawings and returns counts by sheet and device code. The harness holds those numbers in memory. A fresh Pi session completes the requested package, records each physical device and its drawing location, and exports quantities and extensions from the reopened deliverable. Only after that session finishes does the harness release the first count. Python compares counts and prices. If discrepancies remain and time permits, a repair session revisits the cited drawing and the harness runs the checks again.

A disagreement is evidence for inspection. A detail view can depict an installation already counted on a plan, and a drawing and a price catalog can use different item labels. Replacing the primary quantity with the reviewer's number automatically would turn either ambiguity into a new error.

## What we have measured

The clean synthetic package passed. The first verifier detected a missed device, a duplicated detail, a wrong price, a stale line extension, and an omitted item class in five deliberately flawed packages. In a separate case, removing the same device from the ledger and workbook defeated the reconciliation. When an independent tally retained that device, the comparison identified the sheet and item with the mismatch. This experiment tests the checking logic. Its text-labelled symbols and known plan regions leave open how reliably a model can count unfamiliar drawings.

The organizers' published Pi run recorded a reward of 0.382609 on the public device takeoff. We are using that value as historical context. Our comparison uses fresh control and treatment runs with the same model and task revision. [Organizer manifest](https://github.com/physical-engineerings-last-exam/submission-template/blob/22c26a93a9e4974b16e4351faab0e860ff9fb24f/artifacts/manifest.json)

## Evidence to add before submission

- Report measured control and treatment scores, actual token usage and time. Trace one discrepancy from its drawing evidence through the correction and official grader outcome.
- Compare both model families on the public dev set. Include a score-versus-cost plot and a 29-task failure breakdown, with missing measurements identified.
- Describe the engineer's workflow for the selected dev task using documented evidence or an attributed review. Add the cover image and final entry commit after artifact validation.
