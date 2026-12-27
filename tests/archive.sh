#!/bin/bash
# Same arguments as tools/release.sh. Leave the checked files for upload.
set -euo pipefail
unset CDPATH
cd "$(dirname "$0")/.."
name=vintage-$1-linux-x86_64
work=$(mktemp -d)
trap 'rm -rf "${work:?}"' EXIT

tools/release.sh "$@"
mv .scratch/release "$work/first"
(umask 077; TAR_OPTIONS=--format=posix GZIP=-1 POSIXLY_CORRECT=1 tools/release.sh "$@")
diff -r "$work/first" .scratch/release
assets=$PWD/.scratch/release
first=$work/first/$name.tar.gz
tools/compare-archives.sh "$first" "$assets/$name.tar.gz"
# Change just one byte of the gzip timestamp. All members still match.
printf '\001' | dd of="$first" bs=1 seek=4 conv=notrunc status=none
if tools/compare-archives.sh "$first" "$assets/$name.tar.gz" > "$work/report"; then
  echo "the comparison missed a changed byte" >&2
  exit 1
fi
grep -qF "$(sha256sum "$first")" "$work/report"
(cd "$assets" && sha256sum -c "$name.tar.gz.sha256")
mkdir "$work/empty" "$work/home"
tar -xf "$assets/$name.tar.gz" -C "$work/empty"
folder=$work/empty/$name
cmp README.md "$folder/README.md"
cmp LICENSE "$folder/LICENSE"
git ls-files -z docs | while IFS= read -r -d '' file; do cmp "$file" "$folder/$file"; done
for project in bumpalo crossbeam fdlibm flume rustix; do
  grep -qF "third_party/$project/" "$folder/LICENSES-OF-OTHERS.txt"
done

cd "$folder"
env -i HOME="$work/home" PATH=/usr/bin:/bin LC_ALL=C bash -euo pipefail <<'CHECK'
./vintage.sh keygen -o key.txt 2>public.txt
./vintage --encrypt -i key.txt -o notes.age examples/notes.txt
./vintage --decrypt -i key.txt notes.age > actual
diff -u - actual <<'EXPECTED'
hello
EXPECTED
CHECK
