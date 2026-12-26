# Our agent could not see the drawings, so it wrote a PNG decoder

Three development tasks supply their drawings as image sheets. Our agent opened them, but the model behind it received no images. It did not report a problem. It wrote its own PNG decoder in Python, scanned for blocks of color, and inferred equipment rows from pixel positions. By keyword count, 359 of its 587 tool calls in these three tasks concerned images. The longest attempt ran for 112 minutes. All three hit the reply limit and ended with empty exports.

Nothing crashed and nothing warned us. The cause of the blindness was one missing setting. Our agent runtime treats any model that it does not recognize as text only. We found the same silent fault three times: for Qwen4, for Gemma 4 and for the Gemini 4 family. After this fix and other changes, the mean local score on the 29 development tasks went from 0.203 to 0.324 with Qwen4-35B-A3B. Each version has one scored result per task.

The same default also cut every model reply at 16,384 tokens. Ten baseline tasks had delivered nothing, and all ten had hit that limit. We raised it to 32,768 and made the harness resume a reply that was cut off. Limit hits fell from 29 to 8. Seven of the ten tasks now score, and they account for 55% of the gain. The seven baseline tasks that had opened an image account for 16%. The two groups share two tasks, and we did not test each change alone, so these shares do not prove a cause.

**The lesson for agent builders: test what the model receives, not what the agent says it did.**

## How the harness works

![Runtime components and the three task routes, with model calls and Python checks marked](figures/01-architecture.png)

The harness builds on the [Pi starter](https://github.com/physical-engineerings-last-exam/submission-template/tree/22c26a93a9e4974b16e4351faab0e860ff9fb24f). The brief selects one of three routes.

- **Drawing takeoffs:** a separate session counts devices first. The main session does not see that count until its own work is checked.
- **ZIP packages:** writers generate Python scripts. The harness checks the syntax, runs each script and reopens each file. If delivery fails, it packages the completed files.
- **Other tasks:** one session works directly in the task container.

Python checks file names, archive integrity, arithmetic and agreement between drawings and workbooks. These checks do not call a model.

## One package against an engineer's review

The cooling tower task asks for eight files that replace three rooftop plants. An early version delivered all eight in 30 minutes and scored 0.136. That package is in the repository history at the harness commit below. We compared its laboratory plant with the order in which an engineer would normally check it.

| Engineer's check | What the agent delivered |
|---|---|
| Fix the weather basis from the governing document | 78°F design wet-bulb temperature on the drawing, 43°F in the workbook |
| Confirm the heat balance | 17.3 million BTU/h at 3,820 gpm implies a range of about 9.1°F. The workbook states 10°F |
| Check that each water term is plausible | Evaporation 1.5 kgal, drift 2,798.9 kgal, blowdown 799.7 kgal |
| Recompute the annual total | Reported makeup 3,600 kgal. Its own 180 scenarios sum to 8,197 kgal |
| Compare peak demand with spare capacity, which the brief sets as its limit | 793.5 kW against 500 kW, on the same sheet |

Wet-bulb temperature limits how cold a tower can make its water. A tower cools mainly by evaporation, and drift is the small spray that escapes. The agent reversed their scale, yet the three water terms add up to its reported makeup. **A sum check passes. A check of physical plausibility does not.**

The agent handled structure well: required sheets, required columns, 180 scenarios. It never stopped at a number that should have ended the design. This is our reading of the files, not a licensed review.

## What failed, and what did not help

![Outcomes of the 29 development tasks](figures/03-coverage.png)

| Outcome on 29 tasks | Baseline | Now |
|---|---:|---:|
| Positive score | 16 | 25 |
| Zero, files delivered | 3 | 3 |
| Zero, nothing delivered | 10 | 1 |

Against the baseline, 18 tasks improved, 7 fell and 4 stayed at 0. The largest fall was 0.256. Two tasks supplied 39% of the total gain.

**Six hours without a first draft.** The one empty result is a site model for a data center campus. The agent made 1,729 model requests and used 238 million tokens, 37% of the run. It moved buildings around a plan until the time limit. The IFC file that it had to fill was still the supplied template. Its last message was "Let me run the final comprehensive verification".

**Silence about missing input.** In the baseline, the agent made 12 image reads across seven tasks, and none reached the model. Our logs contain no message in which it said that it could not see an image. Gemma, when blind, opened one drawing three times, searched the PNG file for text, and delivered an empty template that it called "structurally sound".

**Sight was not enough.** With images working, Gemma copied three service cross-sections from a drawing schedule exactly: 683 × 127, 128 × 147 and 114 mm. In that same unfinished run it laid out a 27-metre hall on a 60-metre grid. In the full run it scored 0 on this task. The brief names a validation command to run before submission. The agent did not run it, claimed a clash-free model, and the grader found 214 schema violations.

**A setting that did nothing.** We lowered reasoning effort to speed up early delivery. Captured requests later showed that three effort levels produced identical requests for our local model.

**A check that was too late.** Our package review waited for all eight files. In one run three drawings were missing, so the review never ran, although the finished workbooks already described a year of 9,989 hours.

**The failures that survived the fixes.** With images, Qwen4 still scored 0 on both routing tasks, and both final messages claimed success.

- *It explained the error away.* The validator told the agent that its model used an abstract entity. The agent wrote "This is a known IFC4 quirk", ran the validator again, saw the same message, and reported "Valid IFC4". The grader rejected the file with 343 violations, starting with that entity.
- *Its check shared its mistake.* The second model declares millimetres but stores metres, so the hall is 1,000 times too small. The agent's own checker multiplied by 1,000 again, and its report says "All gates pass". The grader measured 98 mm of routes. The reference length is 191 m.

**A check that the agent writes itself can repeat the agent's error.**

## Two models, one harness

Both models ran the same commit, dataset revision and time limits on self-hosted servers. Qwen4 judged both.

| Metric | Qwen4-35B-A3B | Gemma 4 26B |
|---|---:|---:|
| Tasks measured | 29 | 29 |
| Mean score | 0.324 | 0.065 |
| Positive | 25 | 20 |
| Zero, files delivered | 3 | 9 |
| Zero, nothing delivered | 1 | 0 |
| Median tokens per task | 4.6 million | 2.7 million |
| Total tokens | 651 million | 129 million |

Gemma always delivered something. Its problem was the content.

**Solar supplemental review (0.909 against 0.013).** The procedure requires the lowest daytime load over twelve complete months. Qwen4 found 2,400 kW, passed that one screen, and marked the other four inconclusive because the records were missing. It sent the project to a study agreement. Gemma took 4,071 kW from the most recent days only, checked one screen of five, and let the project proceed. Those are opposite decisions on the same records.

**Fill compaction (0.417 against 0.111).** Both models rejected the fill, and both noticed that the laboratory had used the wrong test standard. Only Qwen4 noticed that the fill came from a stockpile with no laboratory reference of its own. It then judged the fill against the other source's reference anyway and marked two of four locations as passed. Gemma called that reference the governing one. **A correct verdict can hide a missing reason.**

Gemma ran as a 4-bit version on a different GPU. Differences therefore mix model, quantization and hardware, and we do not compare run times. Qwen4 may also favor its own outputs as a judge.

## Where the compute went

![Score against tokens per task, and score retained at each token budget](figures/02-compute.png)

Fifteen tasks used at most 5 million tokens each. They earned 72% of the summed score with 4% of all tokens. The seven tasks above 30 million tokens used 76% of all tokens and earned 6%. A budget of 27.8 million tokens per task keeps 91% of the score.

This is a retrospective split. It does not show what a hard limit would have scored. The four tasks at zero used 55% of all tokens. If they only reached the 0.375 average of the other 25, the mean would rise from 0.324 to 0.375. The larger reserve is in tasks that already score: 22 of the 25 are at or below 0.52.

## What produced these artifacts

| Item | Value |
|---|---|
| Harness commit of the artifacts | `afedd7be7fefb1d42c9aa1eb0c1b3ee52fd4d439` |
| Generating model | Qwen4-35B-A3B, self-hosted with vLLM |
| Local judge | Qwen4-35B-A3B, self-hosted |
| Dataset revision | `cff3e546` |
| Declared Stage 2 model | `google-cloud/claude-opus-5-5` |

Local runs changed only `submission.yaml`, to point at the self-hosted model. The manifest therefore names a local commit, `4b6040d`. The baseline is commit `5c6520a`. We changed author details in the history after the runs. This changed commit numbers but no files. Six baseline tasks and six Gemma tasks come from a later attempt, because their environments had failed to build before the model started.

As a check, we graded the exported files again in fresh containers with the same judge. The mean was 0.317, and no scoring task dropped to 0. Seven tasks changed, by up to 0.195, although their files did not. The judge itself therefore adds noise.

We reran two Qwen4 tasks once on the same commit, under a rule that we wrote down before the reruns. A server outage had cut off `data-center-site-model`, which scored 0 both times. Other jobs had slowed the server during `heat-rejection-life-cycle-cost`, which went from 0 to 0.221. The runner flagged only the first; the second was our decision. Without the reruns the mean is 0.316.

The [organizers' FAQ](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/771070) allows a different generating model when the writeup documents it. We have no measured run of the declared model. We tested its request format offline only. The manifest names Qwen4, and no local score here describes the declared model.

## What we would do next

Require a valid first version of each file early, and improve it from there. Run every check that a brief names before the agent may finish. Test physical plausibility as soon as one workbook exists. And start each run with one image that the model must describe correctly.

*Writeup and figures licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).*