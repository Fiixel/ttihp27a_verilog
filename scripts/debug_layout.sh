#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
source var.sh
source ~/ttsetup/venv/bin/activate
run=$(mktemp -d runs/debug-XXXXXX)
echo "$run"
python -m librelane --pdk-root "$PDK_ROOT" --docker-no-tty --dockerized \
  --pdk-root "$PDK_ROOT" --pdk "$PDK" --run-tag debug --force-run-dir "$run" \
  --hide-progress-bar --override-config SYNTH_HIERARCHY_MODE=keep src/config_merged.json \
  > "$run.log" 2>&1 || { tail -25 "$run.log"; exit 1; }
python scripts/tinypio_viewer.py "$run"
