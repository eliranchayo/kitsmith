#!/bin/sh
# full local gate: lint, types, tests. Exits non-zero on any failure.
set -e
uv run ruff check .
out=$(uv run pyright 2>&1); echo "$out" | tail -1; echo "$out" | grep -q "^0 errors" || { echo "$out" | grep error:; exit 1; }
out=$(uv run pytest -q "$@" 2>&1) || { echo "$out" | tail -40; exit 1; }  # a pipe would hide the exit code
echo "$out" | tail -2
