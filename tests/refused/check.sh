#!/bin/bash
# Exercise the patch runner without building anything.
set -euo pipefail
unset CDPATH MODULE
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/tests/refused/"{work/other,code/toy} "$tmp/toy"
cp tests/refused/code.sh "$tmp/tests/refused/"
cd "$tmp"
touch tests/refused/work/other/marker
printf 'start\ngood\nend\n' > toy/text
cat > stub <<'END'
package=${1#//}
echo "wrong text"
grep -qx good "${package%:*}/text"
END
export RATTLE_BUILD="bash stub"
change=tests/refused/code/toy/change.patch
printf 'Refused: wrong text\n--- a/text\n+++ b/text\n@@ -1,3 +1,3 @@\n start\n-good\n+bad\n end\n' > "$change"
bash tests/refused/code.sh
test -e tests/refused/work/other/marker || { echo "another run was removed" >&2; exit 1; }
sed -i 's/ start/ missing/' "$change"
if bash tests/refused/code.sh >log 2>&1; then echo "stale patch passed" >&2; exit 1; fi
