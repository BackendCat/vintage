#!/bin/bash
# Prints the licences of all code by others that the built program contains.
# Usage: tools/licenses.sh PASSHASH RATCHET, the folders of these libraries.
# Rattle's library is linked into each program. Not every part of it is in this one, but all its licences are given, since
# that is simpler to keep true than a choice. The same goes for the two libraries.
set -euo pipefail
unset CDPATH
shopt -s lastpipe  # Keep the table of printed texts across pipelines.

cd "$(dirname "$0")/.."
upstream=.cache/upstream

echo "The program is under the MIT license, in the file LICENSE beside this one."
echo "It contains code by others, under the licenses below."

# The same text often lies in several folders.
declare -A printed
print() {
  hash=$(sha256sum < "$2")
  printf '\n%s\n%s\n\n' "$(printf '=%.0s' {1..80})" "$1"
  if [[ -n ${printed[$hash]:-} ]]; then
    echo "The same text as for ${printed[$hash]}."
    return
  fi
  printed[$hash]=$1
  cat "$2"
}
# Every licence and notice below the folder $2, under the name $1.
print_all() {
  [[ -s "$2/LICENSE" ]] || { echo "missing $2/LICENSE" >&2; exit 1; }
  find -L "$2" \( -name .cache -o -name .scratch -o -name 'bazel-*' -o -name tests \) -prune -o -type f \
    \( -iname 'license*' -o -iname 'notice*' -o -iname 'copying*' -o -path '*/licenses/*' \) -print0 | LC_ALL=C sort -z |
    while IFS= read -r -d '' file; do
      print "$1: ${file#"$2/"}" "$file"
    done
}
print "curdle, https://github.com/oddurs/curdle, for Poly1305" sealing/licenses/curdle-MIT
print "RustCrypto, https://github.com/RustCrypto/stream-ciphers, for ChaCha20" sealing/licenses/chacha20-MIT
print_all "rattle-mlkem, https://github.com/mikekelly/rattle-mlkem" third_party/rattle-mlkem
print_all "rattle-sha3, https://github.com/mikekelly/rattle-sha3" third_party/rattle-sha3
print "rattle-x25519mlkem768, for the proofs of key checks" third_party/rattle-x25519mlkem768.LICENSE
print_all "passhash, https://github.com/BackendCat/passhash" "$1"
print_all "ratchet, https://github.com/BackendCat/ratchet" "$2"
print "Rattle, https://github.com/anthropics/rattle" $upstream/LICENSE
print "Rattle: NOTICE" $upstream/NOTICE
print "Rattle: rattle/NOTICE" $upstream/rattle/NOTICE
find $upstream/rattle/library $upstream/rattle/third_party/{bumpalo,crossbeam,fdlibm,flume,rustix} -type f -path '*/third_party/*' ! -name '*.rt' \
  \( -iname '*license' -o -iname 'license*' -o -iname 'copying*' -o -iname 'authors' -o -iname 'copyright*' -o -iname 'notice*' \) -print0 | LC_ALL=C sort -z |
  while IFS= read -r -d '' file; do
    print "Rattle: ${file#"$upstream/"}" "$file"
  done
