#!/bin/bash
# Makes the file of a release in `.scratch/release/`: an archive with the program, its wrapper and all licences. Beside it lies
# its SHA-256. This publishes nothing.
# Usage: tools/release.sh VERSION [PROGRAM]
# PROGRAM is what a build with all proofs made. Without it, that build is done first. What `tools/unproved.sh` makes is not
# for a release, and this script can't tell the two apart. PASSHASH and RATCHET name the folders of these libraries, at the
# versions in MODULE.bazel.
set -euo pipefail
unset CDPATH

cd "$(dirname "$0")/.."
umask 022
unset TAR_OPTIONS GZIP POSIXLY_CORRECT
version=$1
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] && grep -Fxq "    version = \"$version\"," MODULE.bazel || {
  echo "expected the version in MODULE.bazel" >&2
  exit 1
}
changes=$(git status --porcelain)
if [[ -n $changes ]]; then
  echo "there are changes without a commit, so nobody could make the same release" >&2
  exit 1
fi
if [[ $# -lt 2 ]]; then
  bazel build //programs/vintage_cli
fi
program=${2:-bazel-bin/programs/vintage_cli/vintage_cli}
if [[ $(file -bL "$program") != *static* ]]; then
  echo "$program needs libraries of the system" >&2
  exit 1
fi

if [[ $("$program" --version) != "v$version" ]]; then
  echo "$program is another version" >&2
  exit 1
fi

name=vintage-$version-linux-x86_64
mkdir -p .scratch
out=$(mktemp -d .scratch/pack.XXXXXXXX)
trap 'rm -rf "${out:?}"' EXIT
mkdir "$out/$name"
install -m 755 "$program" "$out/$name/vintage"
install -m 755 programs/vintage_cli/vintage.sh "$out/$name/"
tools/licenses.sh "${PASSHASH:-.cache/passhash}" "${RATCHET:-.cache/ratchet}" > "$out/$name/LICENSES-OF-OTHERS.txt"

# Only tracked documents, linked files and example inputs belong in the archive.
git -c tar.umask=0022 archive HEAD -- \
  LICENSE README.md CHANGELOG.md docs CONTRIBUTING.md SECURITY.md examples/notes.txt \
  examples/by_parts/src/main.rs programs/vintage_cli/vintage.sh specs/Lib.antt third_party/README.md \
  third_party/rattle-x25519mlkem768.LICENSE hybrid/lemmas/Agreement.antt payload/lemmas/Deferred.antt \
  recipients/lemmas/Wrapping.antt recipients/specs/Lib.antt | tar -xf - -C "$out/$name"

committed=$(git log -1 --format=%ct)
(
  cd "$out"
  tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$committed" -c "$name" | gzip -n9 > "$name.tar.gz"
  sha256sum "$name.tar.gz" | tee "$name.tar.gz.sha256"
  rm -r "${name:?}"
)
# Leave no files from a previous version in the upload.
rm -rf .scratch/release
mv "$out" .scratch/release
trap - EXIT
