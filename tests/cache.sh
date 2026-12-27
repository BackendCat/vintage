#!/bin/bash
# Exercise the downloader with a synthetic vector and no network.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
for dir in archives acvp hpke wycheproof; do
  grep -Fqx "            .cache/tools/$dir" .github/workflows/proved.yml
done
sed -n '/^get() {/,/^}/p' tests/fetch.sh > "$tmp/get.sh"
source "$tmp/get.sh"
curl() { return 22; }
echo sample > "$tmp/vector"
digest=$(sha256sum "$tmp/vector")
get "${digest%% *}" "$tmp/vector" unused
echo changed > "$tmp/vector"
if get "${digest%% *}" "$tmp/vector" unused >/dev/null 2>&1; then exit 1; fi
