# Eight files, one water balance that didn’t add up

Our agent delivered all eight files for a cooling tower replacement in 30 minutes. Its local score was **0.135714 out of 1**. One workbook reported 3.6 million gallons of annual makeup water. Its own operating scenarios implied 8.2 million.

We found two places to intervene. Test each calculation as soon as its workbook exists. Then test the relationships between files when the package is complete. Our harness originally waited for the whole package before checking those relationships. The next run showed exactly what that decision cost us.

## Start with a number an engineer can challenge

Cooling towers lose water through evaporation, drift and deliberate discharge. The replacement supply is called makeup water. Its annual volume affects both the water bill and the comparison between equipment options.

An engineer reviewing the design could ask a question before opening a vendor catalog. Does the annual volume equal the sum of the individual operating periods? For each period, multiply makeup flow in gallons per minute by hours and by 60. Divide the sum by 1,000 to report thousands of gallons (kgal).

We reopened the three calculation workbooks from pilot `5dc7cd3` and summed all 180 rows in each OffDesign sheet.

| Plant | Reported kgal | Recomputed kgal | Difference |
|---|---:|---:|---:|
| ANNEX | 10,138.8 | 10,663.0 | +524.2 |
| CUP | 10,138.8 | 10,649.8 | +511.0 |
| LAB | 3,600.1 | 8,197.4 | +4,597.3 |

LAB’s discrepancy alone exceeds its entire reported annual volume. This check identifies a conflict. It cannot establish which input is correct.

We compared the LAB package with the order in which an engineer would normally check it.

| Engineer's check | What the agent delivered |
|---|---|
| Fix the weather basis from the governing document | 78°F design wet-bulb temperature on the drawing, 43°F in the workbook |
| Confirm the heat balance | 17.3 million BTU/h at 3,820 gpm implies a range of about 9.1°F. The workbook states 10°F |
| Check that each water term is plausible | Evaporation 1.5 kgal, drift 2,798.9 kgal, blowdown 799.7 kgal |
| Compare peak demand with spare capacity, which the brief sets as its limit | 793.5 kW against 500 kW, on the same sheet |

Wet-bulb temperature limits how cold a tower can make its water. Copying either value across both documents would clear a consistency warning without resolving the source question. The water terms are the subtler failure. A tower cools mainly by evaporation, and drift is the small spray that escapes. The agent's evaporation and drift are reversed in scale, yet the three terms add up to its reported makeup. A sum check passes. A check of physical plausibility does not.

The agent held the required file structure and populated 180 scenarios. It never stopped at a number that should have ended the design. This is our reading of the files, not a licensed review.

## How the harness works

![Runtime components and the three task routes, with model calls and Python checks marked](figures/01-architecture.png)

The harness builds on the [Pi starter](https://github.com/physical-engineerings-last-exam/submission-template/tree/22c26a93a9e4974b16e4351faab0e860ff9fb24f). It communicates through the evaluation kit’s task bridge. The brief determines the workflow.

For repeated drawing and workbook packages, a bounded research pass retains excerpts even if it times out. Writers generate Python scripts with tool calls disabled. The harness checks syntax before execution. Helpers reopen files before moving them into a staging folder. If delivery fails, the harness can package completed work from that folder.

For supported drawing takeoffs, a fresh session counts devices. We withhold that tally while the main session builds the deliverable. A ledger can balance when both the ledger and the bill of materials omit the same device. A second count can expose that omission, although both sessions share the model and source files.

## A controlled failure

We made two temporary copies of the eight-file package. We omitted only the LAB drawing from one copy and rebuilt both ZIPs. We ran the same archive checker twice on each copy, changing only whether it received the list of required files.

| Package | Integrity check alone | Integrity plus eight required names |
|---|---|---|
| Original contents | Pass | Pass |
| LAB drawing omitted | Pass | Fail, missing CT_SCHEDULE_LAB.dxf |

The stronger check detected the omission without a model call. It still accepted the original package with the water discrepancy. The two checks answer different questions.

## Where the time went

![Local score against elapsed minutes for eight heat-rejection pilots](figures/02-compute.png)

Four runs illustrate how the failure moved through the workflow. Each used the same heat-rejection task and local model.

| Revision | Minutes | Input tokens | Output tokens | Files | Score |
|---|---:|---:|---:|---:|---:|
| e6914ca | 119.7 | 40,338,696 | 465,152 | 0/8 | 0 |
| d6fe284 | 28.6 | 8,678,760 | 242,708 | 1/8 | 0 |
| 5dc7cd3 | 30.2 | 12,205,102 | 144,502 | 8/8 | 0.135714 |
| 38bef46 | 29.4 | 13,673,647 | 145,973 | 5/8 | 0 |

The first run was still reading references during recovery. The second bounded research, but the writers passed missing-response messages and Markdown fences to Python. Only the register survived. After response validation and retries, the third run produced all eight files with help from recovery.

In the fourth run, the drawing writer referenced an undefined variable, violated the filename contract on retry, then returned an unterminated string. The workbook writer recovered. Both the primary pass and ZIP recovery timed out. All three drawings were missing, so the new paired reviewer never ran.

Yet the workbooks already contained a detectable failure. Each had 20 scenarios against a minimum of 40. Each represented **9,989 hours**, exceeding a 365-day year by 1,229 hours. The next check to move earlier is a comparison of row count and total duration against the brief, before waiting for drawings.

The longest run took nearly four times as long as the complete delivery. Revisions changed, and input counts include cached tokens. Elapsed time is a compute proxy. These observations cannot establish dollar cost, a scaling plateau or a causal effect of a larger budget.

## Coverage and reproducibility

![Four tasks with pilot evidence, 25 unmeasured, and counts of zero and positive scores](figures/03-coverage.png)

Across 25 pilot directories, 28 attempts received measurements. Seven scored above zero, 21 scored zero and one additional attempt never ran. Both launches of the 29-task suite exhausted disk space during setup. Neither yielded a benchmark score.

The kit imported one selected positive example per task from earlier runs. These are the highest observed local scores, selected retrospectively. Selection favors tasks with more attempts. The [manifest](artifacts/manifest.json) records each run’s provenance.

| Task | Measured attempts | Archived revision | Local score |
|---|---:|---|---:|
| Device takeoff | 16 | 3cf4e19 | 0.191304 |
| Division 26 specifications | 3 | 2a5a443 | 0.211766 |
| Heat rejection | 8 | 5dc7cd3 | 0.135714 |
| Wind diaphragm shear | 1 | 842c477 | 0.152381 |

The takeoff export used dataset revision `9ca4de83`. The other three used `cff3e546`. The kit reports four usable exports and 25 missing tasks. Missing tasks count as zero under the [artifact rules](https://github.com/ngohlong/ple/blob/5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2/docs/artifacts.md). The harness has changed since these runs.

| Model | Role | Evidence |
|---|---|---|
| Qwen4-35B-A3B via vLLM | Local agent and configured judge | Four development tasks across revisions |
| Claude Opus 5.5 | Sponsored competition configuration | No measured run here |

We generated every committed development artifact with Qwen4-35B-A3B on our own vLLM server, through `eval/run.py`. The same model judged the rubric tasks. We then declared `google-cloud/claude-opus-5-5` in `submission.yaml` for Stage 2. The [organizers' FAQ](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/771070) allows this switch when the writeup documents it. The manifest therefore names Qwen, and no local score here describes Opus 5.5.

Using the same model for generation and rubric judging can introduce bias. We have no full 29-task comparison between models. A fair comparison would hold the harness, task revision and time budget fixed, and record missing deliveries alongside paired scores.

## Follow-up on delivery failures

Separately from the four committed exports, we measured all 29 tasks at `50d27b6` on dataset `cff3e546`. We combined the first valid measurement per task across a local Qwen4-35B-A3B run and its retries, through 24 December. Three tasks earned partial credit on retry, including the emergency spillway check (0.567568). Three other tasks failed their service health checks before the agent could start. We rebuilt their images and measured them on 24 December. Of all 29 tasks, sixteen earned partial credit, three scored zero with files, and ten produced empty exports. The local mean was 0.202919.

Empty exports consumed 13,238 seconds, or 41.9% of measured runtime. All ten runs hit an output length limit at least once. That association alone cannot explain why delivery failed.

We later found a configuration error in our own setup. Pi treated the self-hosted model as text only and capped each reply at 16,384 tokens. We captured real Pi requests against a stub server. Each image read was replaced by a placeholder, and three different reasoning levels produced identical requests. In the baseline, the agent made 12 image reads across seven tasks, some of them repeats, and Pi passed none of the images to the model. Three tasks supply their drawings as image sheets: two routing tasks and the device takeoff. All three ended with empty exports. The cooling water brief warns that some source documents have no text layer and must be read as images. Our logs contain no message in which the agent said that it could not see an image. The corrected settings have no measured score yet.

Score and compute were concentrated in different tasks. The 22 tasks that used at most 5 million tokens each earned 92% of the summed score. The seven larger tasks used 75.5% of all tokens and earned the remaining 8%. This is a retrospective split of one run, so it does not show what a hard limit would have scored.

The data hall device takeoff accounted for 6,714 of the 13,238 empty-export seconds. The early pass timed out without a delivery receipt. Its prompt asked for a usable package and three audit tables in the same pass. We moved the tables to the main pass. We also lowered reasoning effort during early delivery, but in those runs the setting never reached the local model. A matched rerun must establish whether the package arrives sooner and whether its quantities remain accurate.

The current code clarifies bare filenames for writers, protects unique drawing and workbook pairs during revision, and recovers empty archives only from complete staging. The clearest lesson came from the five-file failure. A missing drawing should delay a drawing comparison. It should never delay counting the hours in a workbook.

*Writeup and figures licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).*
