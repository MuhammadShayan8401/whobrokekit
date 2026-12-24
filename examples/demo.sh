#!/usr/bin/env bash
# Makes a tiny broken project and analyzes it.
set -e
dir=$(mktemp -d); cd "$dir"
git init -q; git config user.email demo@example.com; git config user.name demo
echo 'def total(a, b): return a + b' > app.py
printf 'from app import total\n\ndef test_total():\n    assert total(2, 3) == 5\n' > test_app.py
git add .; git commit -qm good
echo 'def total(a, b): return a - b' > app.py
git commit -qam bad
whobroke analyze --test test_app.py::test_total || true
