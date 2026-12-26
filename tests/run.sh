#!/bin/bash
# Builds the program without proofs and tests it, and its parts. Usage: tests/run.sh
# VINTAGE names another program to test, such as the one that the proved build made. `tests/fetch.sh` has to run once before.
set -euo pipefail

cd "$(dirname "$0")/.."
tools/unproved.sh tests/driver
[ -n "${VINTAGE:-}" ] || tools/unproved.sh programs/vintage_cli
for script in blocks vectors compare damage program; do
  "${PYTHON:-python3}" -B "tests/$script.py"
done
