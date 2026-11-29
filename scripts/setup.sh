#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -sm)" != "Darwin arm64" ]]; then
  echo "The bundled installer targets Apple Silicon macOS. See README for external services."
  exit 1
fi
mkdir -p .runtime/bin .runtime/logs
if [[ ! -x .runtime/bin/micromamba ]]; then
  curl -fsSL --retry 3 https://micro.mamba.pm/api/micromamba/osx-arm64/2.10.0 | tar -xj -C .runtime bin/micromamba
fi
export MAMBA_ROOT_PREFIX="$PWD/.runtime/mamba"
if [[ ! -x .runtime/tools/bin/llama-server || ! -x .runtime/tools/bin/pg_ctl ]]; then
  .runtime/bin/micromamba create --yes -p "$PWD/.runtime/tools" -f scripts/macos-arm64.lock
fi
python3 -c 'import sys; assert sys.version_info[:2] == (3,13), "Use Python 3.13 for this lockfile"'
[[ -x .venv/bin/python ]] || python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
.venv/bin/python scripts/download_models.py
echo "Setup complete. Run ./Shortlist.command"
