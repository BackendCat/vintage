#!/bin/bash
# Compiles a program and the packages that it uses without proofs, optimized, into `.scratch/unproved/`.
# That is for tests only: in a build without proofs, even safe code can corrupt memory. Nobody's files should meet it.
# Usage: tools/unproved.sh FOLDER
# The compiler's checkout is `.cache/upstream`. Its built library is there too, or in the folder $RATTLE_LIBRARY.
# The sources of passhash and ratchet are `.cache/passhash` and `.cache/ratchet`.
set -euo pipefail
unset CDPATH

cd "$(dirname "$0")/.."
upstream=.cache/upstream/rattle
library=(core os access heap global alloc std)
hashing=.cache/passhash/hashing
x25519=.cache/ratchet/curve/third_party/rattle-x25519
sha3=third_party/rattle-sha3
mlkem=third_party/rattle-mlkem
# In the order in which they use each other.
crates=(
  $hashing/sha256 $hashing/kdf $x25519/rfc7748 $x25519/x25519 .cache/ratchet/matrix_encoding .cache/ratchet/randomness
  .cache/passhash/sealing/chacha20 sealing/poly1305 sealing/aead $sha3/fips202 $sha3/keccak $sha3/sha3 $mlkem/fips203 $mlkem/mlkem
  hybrid header payload recipients keys armor .
)
out=.scratch/unproved
mkdir -p $out

interfaces=()
for crate in "${library[@]}"; do
  interfaces+=("$crate=${RATTLE_LIBRARY:-$upstream/bazel-bin/library}/$crate/$crate.rti")
done

folder=$1
program=$(basename "$folder")
below=core,std
roots=()
for crate in "${crates[@]}"; do
  if [ "$crate" = . ]; then name=vintage; else name=$(basename "$crate"); fi
  if [ "$crate" = keys ]; then name=vintage_keys; fi
  roots+=("$name=$crate/src/lib.rt,$below")
  below+=,$name
done

"${RATTLE_COMPILER:-$upstream/build/rattle}" build --unproved -O3 --whole-program --crate-name "$program" \
  --output "$out/$program" --library-crates "$(IFS=,; echo "${library[*]}")" "${interfaces[@]}" \
  "${roots[@]}" "$program=$folder/src/main.rt,$below"
