#!/bin/sh
# Run the same checks CI runs: ruff lint, ruff format, mypy, and pytest.
set -eu
cd "$(dirname "$0")/.."

if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
PY=.venv/bin/python

"$PY" -m pip install -q --disable-pip-version-check -e '.[dev]'
"$PY" -m ruff check .
"$PY" -m ruff format --check .
"$PY" -m mypy
"$PY" -m pytest
