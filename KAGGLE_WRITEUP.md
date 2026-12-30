# Our agent could not see the drawings, so it wrote a PNG decoder

Three development tasks supply their drawings as image sheets. Our agent opened them, but the model behind it received no images. It did not report a problem. It wrote its own PNG decoder in Python, scanned for blocks of color, and inferred equipment rows from pixel positions. By keyword count, 359 of its 587 tool calls in these three tasks concerned images. The longest attempt ran for 112 minutes. All three hit the reply limit and ended with empty exports.

Nothing crashed and nothing warned us. The cause of the blindness was one missing setting. Our agent runtime treats any model that it does not recognize as text only. We found the same silent fault three times: for Qwen4, for Gemma 4 and for the Gemini 4 family.

The same default also cut every model reply at 16,384 tokens. Ten baseline tasks had delivered nothing, and all ten had hit that limit. We raised it to 32,768 and made the harness resume a reply that was cut off.

| Version | Main change | Mean local score, 29 tasks |
|---|---|---:|
| Baseline, `5c6520a` | | 0.203 |
| Version 1, `afedd7b` | Images and longer replies reach the model | 0.324 |
| Version 2, `9aac2be` | Second opinion, one revision, route fix | 0.356 |

All scores use Qwen4-35B-A3B as agent and as judge, with one scored result per task. In version 1, seven of the ten empty tasks scored, and they account for 55% of that gain. We did not test each change alone, so this share does not prove a cause. The three drawing tasks in the story above supply only 5% of that gain.

**The lesson for agent builders: test what the model receives, not what the agent says it did.**

## How the harness works

![Runtime components and the three task routes, with model calls and Python checks marked](figures/01-architecture.png)

The harness builds on the [Pi starter](https://github.com/physical-engineerings-last-exam/submission-template/tree/22c26a93a9e4974b16e4351faab0e860ff9fb24f). The brief selects one of three routes.

- **Drawing takeoffs:** a separate session counts devices first. The main session does not see that count until its own work is checked.
- **ZIP packages:** writers generate Python scripts. The harness runs each script, reopens each file, and packages the completed files if delivery fails.
- **Other tasks:** one main session works directly in the task container.

Version 2 adds two steps to the last two routes. A fresh session derives findings from the source records before the main session starts, and the main session never sees them. After delivery, a third session compares both answers, returns to the records where they differ, and corrects the files. A guard restores the first files if the revision stops early or damages one. It covered 27 of 28 tasks and rolled back 6 revisions, 5 after a timeout. Version 2 also corrects the route choice: one passing word had sent two tasks down the takeoff route. Both rerouted tasks had their revision rolled back, so the revision cannot explain their gain.

## Does a second opinion help?

We wrote the acceptance rule first: 16 short tasks, three runs per version, side by side on one server.

| Check | Limit | Result |
|---|---|---:|
| Mean gain | at least 0.03 | 0.099 |
| 90% bootstrap interval over tasks | above 0 | 0.030 to 0.178 |
| Change on three high-scoring tasks | at least -0.05 | +0.129 |
| Empty deliveries, version 2 against 1 | no more | 0 against 0 |

**The first result was a rejection.** One version 2 run had delivered nothing. Its log showed that the model server had shut down during the run. Our rule repeats a task in both versions after an infrastructure failure. We searched every run for server errors, found four affected pairs, and repeated all four. We chose that search after we had seen the scores. Before the repeats the gain was 0.089.

The full run then gave 0.356. The 16 trial tasks rose from 0.447 to 0.508. The other 13 stayed level, from 0.172 to 0.169: the two rerouted tasks rose from a summed 0.17 to 0.41, and the other 11 fell from a mean of 0.19 to 0.16. The drawing takeoff fell by 0.157 although its route skips the new steps, which shows how much single runs vary.

Our session cut the first round, so ten pairs ran again after we had seen partial scores.

**Where it helped.** The solar supplemental review rose from a trial mean of 0.25 to 0.89, high in all three runs. This one task supplies 40% of the trial gain. Without it the gain is 0.063. A bond estimate scored 1.0 in the full run, but its trial mean moved only from 0.39 to 0.41, so that score was a lucky run.

**Where it hurt.** The solar witness test package fell from 0.955 to 0.343, and it also fell in the trial. A note in the project wiki says that one school received a different inverter from the one on its checklist. Version 1 found the note. In version 2, the logs show no session that found it. The sessions used the checklist, and the package cleared an inverter that is not installed. **Two readers who miss the same record will agree.**

## What the grader found and the agent did not

![Failure breakdown on the 29 development tasks](figures/03-coverage.png)

| Outcome on 29 tasks | Baseline | Version 1 | Version 2 |
|---|---:|---:|---:|
| Positive score | 16 | 25 | 26 |
| Zero, files delivered | 3 | 3 | 3 |
| Zero, nothing delivered | 10 | 1 | 0 |

The last three zeros all ended with a message that claimed success.

**Two routing models, two unit errors.** The brief asks for millimetre units, with placement translations in metres. One script creates the millimetre unit but never attaches it to the project. The grader measured 233 km of routes against a reference of 261 m. The other script declares millimetres and writes every dimension in metres. The grader measured 0.22 m against 191 m. Version 1 made the same error on that task, and the revision did not catch it. Both messages say that all checks pass.

**A site model that arrived.** Version 1 spent 238 million tokens on a data center campus and never replaced the supplied template. Version 2 delivered a model for 14 million tokens. Its closing message reports that over 100 of its own checks pass. It still scored zero: the grader found a road that crosses a noise berm.

**A check that the agent writes itself can repeat the agent's error.**

**An idea that failed.** We lowered reasoning effort to deliver earlier, but three effort levels sent our local model identical requests.

## One package against an engineer's review

The cooling tower task asks for eight files that replace three rooftop plants. An early version delivered all eight in 30 minutes and scored 0.136. That package is in the repository history at commit `afedd7b`. We compared its laboratory plant with the order in which an engineer would normally check it.

| Engineer's check | What the agent delivered |
|---|---|
| Fix the weather basis from the governing document | 78°F design wet-bulb temperature on the drawing, 43°F in the workbook |
| Confirm the heat balance | 17.3 million BTU/h at 3,820 gpm implies a range of about 9.1°F. The workbook states 10°F |
| Check that each water term is plausible | Evaporation 1.5 kgal, drift 2,798.9 kgal, blowdown 799.7 kgal |
| Recompute the annual total | Reported makeup 3,600 kgal. Its own 180 scenarios sum to 8,197 kgal |
| Compare peak demand with spare capacity, which the brief sets as its limit | 793.5 kW against 500 kW, on the same sheet |

Like an engineer, the agent read the standards, drawings, submittals and airport weather. Its first pass ran out of time with no package. In the recovery pass, at step 190 of 237, its script printed the three water terms. It packaged the files at once. It later searched the manual for evaporation, but never compared that with its totals.

A tower cools mainly by evaporation; drift is only escaping spray. The agent reversed their scale, yet the three water terms add up to its reported makeup. **A sum check passes. A check of physical plausibility does not.** This is our reading of the files, not a licensed review.

## Two models, one harness

Qwen4 and Gemma 4 26B both ran version 1 with the same dataset and time limits. Qwen4 judged both. We did not run Gemma on version 2.

| Metric, version 1 | Qwen4-35B-A3B | Gemma 4 26B |
|---|---:|---:|
| Mean score | 0.324 | 0.065 |
| Positive | 25 | 20 |
| Zero, files delivered | 3 | 9 |
| Zero, nothing delivered | 1 | 0 |
| Total tokens | 651 million | 129 million |

Gemma always delivered something. Its problem was the content. In the solar supplemental review, the procedure requires the lowest daytime load over twelve complete months. Qwen4 found 2,400 kW and sent the project to a study. Gemma took 4,071 kW from the most recent days only and let the project proceed. Those are opposite decisions on the same records. This compares single runs: in our later trial, Qwen4 on version 1 averaged only 0.25 on this task.

Gemma ran as a 4-bit version on a different GPU. Qwen4 may also favor its own outputs as a judge.

## Where the compute went

![Score against tokens per task, and score retained at each token budget](figures/02-compute.png)

The second opinion is not free. The median task went from 4.6 to 12.7 million tokens, and the total from 651 to 738 million. Nine tasks used at most 5 million tokens each. They earned 50% of the summed score with 3% of all tokens. The twelve tasks above 30 million tokens used 84% of all tokens and earned 22%. The curve also has a long plateau: 13 million keeps 76% and 36 million keeps only 78%. These splits are retrospective, not hard limits.

In the trial, one run of a task used on average 3.4 million tokens in version 1 and 9.9 million in version 2, for a gain of 0.099. For headroom, the best of the three versions on each task averages 0.407. That picks winners afterwards: a ceiling, not a forecast.

## What produced these artifacts

| Item | Value |
|---|---|
| Harness commit of the artifacts | `9aac2bef42d4a1d6a8f9e1f3d6836249c5457453` |
| Generating model and local judge | Qwen4-35B-A3B, self-hosted with vLLM |
| Dataset revision | `cff3e546` |
| Declared Stage 2 model | `google-cloud/claude-opus-5-5` |

Local runs changed only `submission.yaml`, so the manifest names local commit `bb61b2f`. One routing task lost a server connection and ran again under our rule. It scored 0 both times.

A second grading of version 2 covers 19 tasks, because the model server stopped twice. Three changed, by at most 0.058. The ten tasks not regraded include the two largest gains.

In version 1 we reran two tasks after server problems; without those reruns its mean is 0.316. A second grading of version 1 gave 0.317 and moved one task from 0.22 to 0.02. Some baseline and Gemma tasks come from a later attempt, because their environments had failed to build.

The [organizers' FAQ](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/771070) allows a different generating model when the writeup documents it. We have no measured run of the declared model. No local score here describes it.

## What we would do next

Make the second reader open different records, not only reach its own answer. Measure each delivered model in real units before the agent may finish. Start each run with one image that the model must describe correctly.

*Writeup and figures licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).*
