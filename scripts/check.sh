#!/usr/bin/env bash
# Run the same checks as the CI, using the active Python environment.
set -euo pipefail
cd "$(dirname "$0")/.."

python -m ruff check .
python -m ruff format --check .
python -m pytest -m "not network"
echo "All checks passed."
