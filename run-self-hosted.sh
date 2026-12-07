#!/usr/bin/env bash
# Run from a Docker host with a route to the model. Usage: bash run-self-hosted.sh NEW_OUTPUT_DIRECTORY
set -euo pipefail
: "${PLE_MODEL_ID:?Set to the exact served ID from /v1/models}"
: "${PLE_MODEL_BASE_URL:?Set to the OpenAI-compatible base URL ending in /v1}"
: "${MODEL_API_KEY:?Set in the runner environment}"
arms=(baseline verified)
if [[ $# == 2 && $1 == --verified-only ]]; then
  root=$(cd -- "$2" && pwd)
  [[ -f "$root/results-baseline/results.json" && -f "$root/kit/eval/run.py" && -f "$root/verified/submission.yaml" ]] || { echo 'Incomplete pilot directory' >&2; exit 2; }
  [[ ! -e "$root/results-verified" ]] || { echo 'Verified output already exists' >&2; exit 2; }
  arms=(verified)
else
  [[ $# == 1 ]] || { echo 'Usage: run-self-hosted.sh NEW_DIRECTORY | --verified-only EXISTING_DIRECTORY' >&2; exit 2; }
  mkdir -- "$1"
  root=$(cd -- "$1" && pwd)
  kit_rev=5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2
  entry_rev=1ca25f639f4727a8a204d92454a7bb27a2850fb5
  control_rev=22c26a93a9e4974b16e4351faab0e860ff9fb24f
  checkout_commit() {
    git init -q "$3"
    git -C "$3" fetch -q --depth=1 --filter=blob:none "$1" "$2"
    git -C "$3" checkout -q --detach FETCH_HEAD
  }
  checkout_commit https://github.com/ngohlong/ple.git "$kit_rev" "$root/kit"
  checkout_commit https://github.com/ngohlong/ple.git "$entry_rev" "$root/verified"
  # Read only the control source; the organizer's outputs are excluded.
  git init -q "$root/starter"
  git -C "$root/starter" fetch -q --depth=1 --filter=blob:none https://github.com/physical-engineerings-last-exam/submission-template.git "$control_rev"
  mkdir "$root/baseline"
  git -C "$root/starter" archive FETCH_HEAD -- LICENSE harness.py serve.py taskbridge.py task-tools.ts package.json package-lock.json requirements.txt submission.yaml | tar -x -C "$root/baseline"
  git -C "$root/baseline" init -q
fi
cd "$root/kit"
exit_code=0
for arm in "${arms[@]}"; do
  entry="$root/$arm"
  uv run python - "$entry/submission.yaml" <<'PY'
import os, sys
from pathlib import Path
import yaml
path = Path(sys.argv[1])
spec = yaml.safe_load(path.read_text())
spec['model_api'] = 'openai-compatible/' + os.environ['PLE_MODEL_ID']
spec['model_base_url'] = 'https://llm.example.org/v1'
path.write_text(yaml.safe_dump(spec, sort_keys=False))
PY
  git -C "$entry" add .
  if ! git -C "$entry" diff --cached --quiet; then
    git -C "$entry" -c user.name="PLE runner" -c user.email="runner@localhost" commit -qm 'Configure self-hosted development model'
  fi
  uv run python -m kit validate "$entry"
  if uv run python eval/run.py "$entry" --model-base-url "$PLE_MODEL_BASE_URL" --tasks data-hall-device-takeoff --trials 1 --attempts 1 --out "$root/results-$arm"; then
    continue
  else
    exit_code=$?
  fi
  [[ -f "$root/results-$arm/results.json" ]] || exit "$exit_code"
  echo "$arm evaluation exited $exit_code after writing its report" >&2
done
exit "$exit_code"
