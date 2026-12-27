#!/bin/bash
# Applies each patch of `code/PACKAGE/` to a copy of that package, and passes only if the proved build refuses it with
# every text that the patch names behind `Refused:`. The copy as it is has to build, or a refusal would say nothing.
# Usage: tests/refused/code.sh [PACKAGE..]. `code/vintage/` is for the package at the top.
# RATTLE_BUILD is the command that builds a label, and MODULE goes before the label if another workspace builds it.
set -euo pipefail
unset CDPATH
cd "$(dirname "$0")/../.."

build=${RATTLE_BUILD:-bazel build --noshow_progress}
patches=tests/refused/code
mkdir -p tests/refused/work
run=$(mktemp -d tests/refused/work/run.XXXXXXXX)
trap 'rm -rf "${run:?}"' EXIT
work=$run/package
log=$run/build.log

copy() {
  rm -rf "${work:?}"
  mkdir "$work"
  if [ "$1" = vintage ]; then
    cp -r src specs lemmas proofs BUILD.bazel "$work"
  elif [ "$1" = sealing/chacha20 ]; then
    cp -r "${PASSHASH:-.cache/passhash}/$1/." "$work"
  else
    cp -r "$1/." "$work"
  fi
}

builds() { $build "${MODULE:-}//$work:$(basename "$1")" > "$log" 2>&1; }

if [ $# = 0 ]; then
  found=$(cd "$patches" && find . -name '*.patch' -printf '%h\n' | sort -u)
  [[ -n $found ]] || { echo "no patches in $patches" >&2; exit 1; }
  mapfile -t packages <<< "$found"
  set -- "${packages[@]#./}"
fi
failed=0
count=0
for package in "$@"; do
  copy "$package"
  builds "$package" || { cat "$log" >&2; echo "$package doesn't build without a patch" >&2; exit 1; }

  for patch in "$patches/$package"/*.patch; do
    count=$((count + 1))
    copy "$package"
    patch --quiet --batch --forward --fuzz=0 -d "$work" -p1 < "$patch"
    if builds "$package"; then
      echo "accepted: $patch" >&2
      failed=1
      continue
    fi
    if grep -qE '^Refused:[[:space:]]*$' "$patch"; then
      echo "$patch names an empty refusal" >&2
      failed=1
      continue
    fi
    texts=$(sed -n 's/^Refused: //p' "$patch")
    [ -n "$texts" ] || { echo "$patch names no refusal" >&2; failed=1; }
    while read -r text; do
      grep -qF -- "$text" "$log" || { cat "$log" >&2; echo "$patch: refused, but not with: $text" >&2; failed=1; }
    done <<< "$texts"
  done
done
[ "$failed" = 0 ] && echo "all $count patches are refused where they say"
exit "$failed"
