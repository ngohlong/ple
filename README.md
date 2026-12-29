# PLE engineering agent

This is the team's competition entry branch for Physical-Engineering's Last Exam. The fork's main branch contains the official evaluation kit. This entry uses the Pi starter at commit `22c26a93a9e4974b16e4351faab0e860ff9fb24f` and selects `google-cloud/claude-opus-5-5` for competition evaluation. The archived development outputs come from harness commit `9aac2be`. A self-hosted Qwen4-35B-A3B model generated and judged them. The [competition FAQ](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/771070) allows a different generating model when the writeup documents it. See the writeup for the exact scope and limitations.

## Drawing quantities and cost

Tasks that name a drawing takeoff in a heading, or in a short brief, get a separate counting pass. The reviewer receives the original task in a fresh Pi session and is instructed to work only from source drawings. It returns counts by sheet and item. The harness holds these counts outside the task container while the main agent prepares the deliverable. This prevents the main prompt from including the reviewer's numbers. Both sessions share the underlying task files; read-only behavior by the reviewer is prompted.

The main agent creates the requested engineering package and exports an evidence ledger, source prices, and line items from the reopened deliverable. Python checks scope-adjusted counts, repeated physical IDs, catalog prices and line extensions. A second comparison checks observed quantities against the independent counts. The agent gets one repair pass when checks fail and time permits. Both comparisons run again after that pass. Reviewer timeout is capped at the smaller of 10 minutes and 15% of remaining time. An unavailable count falls back to the ledger audit.

The same model handles both passes, so both can miss an illegible symbol. Catalog aliases and sheets that show the same physical object require review before changing quantities. The pilot assumes per-device pricing and compares normalized costs in the same currency and unit basis.

## Independent findings and one revision

Outside drawing takeoffs, a fresh session first derives findings from the source records (`cross_check.py`). The main session does not see them. After delivery, one more session compares both answers, returns to the records where they differ, and corrects the files. Before that revision the harness copies the files that the brief names or that sit in output folders. It restores the copies if the revision stops early, or if a file is lost or damaged. The first pass takes at most 30 minutes or 20% of the remaining time. The revision takes at most 45 minutes or 50%.

All sessions use the same model and the same files, so they can share a mistake.

## Archive review

Outside drawing takeoffs, the harness routes tasks with a single explicit `submission.zip` destination inside the work directory to the archive workflow. Remaining tasks use one main Pi session. Archive review matches DXF drawings and XLSX workbooks by filename suffix. A revision must preserve existing unique pairs, retain tracked fields and scenario rows, and reduce consistency warnings. See the [Kaggle writeup](KAGGLE_WRITEUP.md).

## Local verification

From this entry directory:

```bash
python -m unittest discover -s tests
PYTHONPATH=. python tests/pilot.py
```

The PDF/workbook pilot requires PyMuPDF and openpyxl. It builds its own two-sheet drawing. The clean workbook passed and five deliberately faulty packages were detected. Dropping the same device from both ledger and workbook passed the arithmetic checks. The independent-count regression detects the discrepancy when the second tally includes the device. These are synthetic fixtures.

## Official evaluation

From a separate checkout of the fork's main branch, with a working local Docker daemon, Harbor, gated dataset access and a configured model route:

```bash
uv run python -m kit validate ../ple-entry
uv run python -m kit check ../ple-entry --env-file /path/to/runner.env
uv run python eval/run.py ../ple-entry --tasks data-hall-device-takeoff --env-file /path/to/runner.env
uv run python eval/run.py ../ple-entry --env-file /path/to/runner.env
uv run python -m kit artifacts ../ple-entry
```

Compare a fresh control from the official Pi starter on the same dataset revision, model endpoint and time limit. Record grader reward, measured duration, token usage, cost, missing artifacts and failed checks. Before submission, generate the 29-task artifact manifest, record in the writeup which commit, model and judge produced it, commit it with the entry, and pin the commit in the Kaggle writeup. Store credentials outside the entry.

The organizers' [published Pi run](https://github.com/physical-engineerings-last-exam/submission-template/blob/22c26a93a9e4974b16e4351faab0e860ff9fb24f/artifacts/manifest.json) recorded a device takeoff reward of 0.382609. There is no official treatment score yet.

[Evaluation kit](https://github.com/ngohlong/ple/tree/main) · [Dataset access](https://huggingface.co/datasets/google/physical-engineerings-last-exam) · [Competition](https://www.kaggle.com/competitions/physical-engineerings-last-exam)
