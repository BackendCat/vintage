#!/bin/bash
# Gets what the tests compare with, each at a fixed version and checked by its SHA-256, into `.cache/tools/`:
# the programs age and rage as their authors released them, and published test vectors.
set -euo pipefail
unset CDPATH

cd "$(dirname "$0")/.."
mkdir -p .cache/tools
cd .cache/tools

get() { # HASH FILE URL
  if ! echo "$1  $2" | sha256sum --check --status 2> /dev/null; then
    mkdir -p "$(dirname "$2")"
    curl -sSfL -o "$2" "$3"
    echo "$1  $2" | sha256sum --check --quiet
  fi
}

get 63d2f666efd5456eff86c956449ecb322f2b6eb6c5a5af4714ebb318650867cd archives/age.tar.gz \
  https://github.com/FiloSottile/age/releases/download/v1.4.0/age-v1.4.0-linux-amd64.tar.gz
get b1b17f1be957953f92540527cbf1deca282a58cba780221d5762483580d4a7af archives/rage.tar.gz \
  https://github.com/str4d/rage/releases/download/v0.13.0/rage-v0.13.0-x86_64-linux.tar.gz
tar -xf archives/age.tar.gz
tar -xf archives/rage.tar.gz

# The vectors of the format, CC0.
cctv=b88c4b206254ac543df240097e0f1fcc6a664821
if [ "$(git -C CCTV rev-parse HEAD 2> /dev/null)" != $cctv ]; then
  git init -q CCTV
  git -C CCTV fetch -q --depth 1 https://github.com/C2SP/CCTV.git $cctv
  git -C CCTV checkout -q FETCH_HEAD
fi

# Wycheproof, Apache-2.0.
wycheproof=https://raw.githubusercontent.com/C2SP/wycheproof/cb2308fa39a7/testvectors_v1
while read -r hash name; do get "$hash" "wycheproof/$name.json" "$wycheproof/$name.json"; done <<'LIST'
fe61d25f90e1bde4461d00eafe61049e5f29bd999f36b766df9cda90906ad53d chacha20_poly1305_test
35c3f5231cf25cc640b524d403461deee9e49441d5d915a3a25b2c8ff5adbe7d x25519_test
9d4381f94c40853bba430245b94968b7390d9175aacd9f1ae4e250a71c78b713 mlkem_768_encaps_test
fde5abe284396f4cb3c4610b90d680f0b57782e94c3365c97aee59e24881ebe4 mlkem_768_keygen_seed_test
e4438ab7d4dd7b6ace7165e45aeed4403082f981f86300c8369f69d3d071060a mlkem_768_semi_expanded_decaps_test
c59c067ae794c343df575dd90f6f7458f51881b11a22d6e9d8677c8d9ee21e90 mlkem_768_test
LIST

# NIST's ACVP server.
acvp=https://raw.githubusercontent.com/usnistgov/ACVP-Server/c719d09ba78c/gen-val/json-files
get 1708c2d54d17a53577cd56694c002ef7a6687baaf05d567a077fee770a56d713 acvp/ML-KEM-keyGen-FIPS203.json \
  $acvp/ML-KEM-keyGen-FIPS203/internalProjection.json
get 42d4cf0816c9998fd43259ffd28773944be096a94dff2140346fa3f6de75f055 acvp/ML-KEM-encapDecap-FIPS203.json \
  $acvp/ML-KEM-encapDecap-FIPS203/internalProjection.json

# HPKE with MLKEM768-X25519, from the implementation that age uses, BSD-3-Clause.
get 963d5c3130d42d150ab0c70379c37b025effe0fa16efc9a15a9b5600a4981c95 hpke/hpke-pq.json \
  https://raw.githubusercontent.com/FiloSottile/hpke/73de0d40e4c029b58240bf5c64b480d44cdc8587/testdata/hpke-pq.json
