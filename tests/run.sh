#!/bin/bash
# Builds the program without proofs and tests it, and its parts. Usage: tests/run.sh
# VINTAGE names another program to test, such as the one that the proved build made. `tests/fetch.sh` has to run once before.
set -euo pipefail
unset CDPATH

cd "$(dirname "$0")/.."
tools/unproved.sh tests/driver
[ -n "${VINTAGE:-}" ] || tools/unproved.sh programs/vintage_cli
for side in reader writer; do
  if refusal=$(tools/unproved.sh tests/forgets/$side 2>&1) || [[ $refusal != *"a value that can't be dropped is lost here"* ]]; then
    echo "a $side that forgets the end of a file has to be refused: $refusal" >&2
    exit 1
  fi
done

# Side by side, each with files of its own. The output of each comes in one piece.
results=$(mktemp -d)
trap 'rm -r "$results"' EXIT
declare -A running
for script in blocks lanes vectors compare damage workers program passphrases locked outputs steps lives backup large; do
  "${PYTHON:-python3}" -B "tests/$script.py" >"$results/$script" 2>&1 &
  running[$script]=$!
done
status=0
for script in "${!running[@]}"; do
  wait "${running[$script]}" || status=1
  cat "$results/$script"
done
exit $status
