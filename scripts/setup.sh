#!/usr/bin/env bash
# Create the virtual environment and install MarketPulse with its dev tools.
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python3}"
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 12))' || {
  echo "MarketPulse needs Python 3.12 or newer. Found: $("$PYTHON" --version)" >&2
  exit 1
}

"$PYTHON" -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt -e ".[dev]"
echo "Ready. Start the dashboard with: make run"
