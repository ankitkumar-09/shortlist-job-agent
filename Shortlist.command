#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python || ! -x .runtime/tools/bin/llama-server || ! -s .runtime/models/planner.gguf ]]; then
  bash scripts/setup.sh
fi
exec .venv/bin/python scripts/run.py
