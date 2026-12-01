#!/bin/sh
# Run the same checks CI runs: ruff lint, ruff format, pytest.
set -eu
cd "$(dirname "$0")/.."

PY=python3
if [ -x .venv/bin/python ]; then
    PY=.venv/bin/python
fi

"$PY" -m pip install -q -e .
"$PY" -m ruff check .
"$PY" -m ruff format --check .
"$PY" -m pytest
