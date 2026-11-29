#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
exec .runtime/tools/bin/llama-server -m .runtime/models/planner.gguf --alias shortlist-planner --host 127.0.0.1 --port 8865 -c 4096 -np 1 -t 4 --jinja
