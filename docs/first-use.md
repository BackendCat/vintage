# Check an encrypted transfer before import

This caller uses the public vintage tag `v0.4.2`. This queue accepts nonempty plaintext. Hold the bytes returned by push until finish succeeds and include the tail returned by finish. The cap of 20 allows up to 2^20 scrypt rounds at 1 KiB each. The cap is clamped to 24. The small cost of 12 and the fixed password are for a test only. The second transfer contains only a header line.

Start in an empty directory on x86-64 Linux with AVX2. Use Bash, Git, GCC, Python 3, curl,
GNU tar, zstd, sha256sum and Bazelisk installed as `bazel`. The compiler
archive is the unofficial Rattle build used in CI. The root module supplies
all overrides, including those needed by dependencies.

```bash
set -euo pipefail
mkdir -p .cache/upstream src proofs
curl -fsSL https://github.com/BackendCat/rattle-prebuilt/releases/download/rattle-3237c1496/rattle-3237c1496-linux-x86_64.tar.zst -o .cache/compiler.tar.zst
echo 'b731d6d0c3fdf9127c165cf757b36b632e22212b0be28afb4628922cb0bb698f  .cache/compiler.tar.zst' | sha256sum -c -
tar --zstd -xf .cache/compiler.tar.zst -C .cache/upstream
echo .cache > .bazelignore
cat > .bazelversion <<'END'
9.3.1
END
cat > .bazelrc <<'END'
build --incompatible_strict_action_env
build --sandbox_default_allow_network=false
build --keep_going
# This takes your options for Rattle's folder.
try-import %workspace%/.cache/upstream/rattle/user.bazelrc
END
cat > MODULE.bazel <<'END'
module(name = "usevintage")
bazel_dep(name = "vintage")
git_override(
    module_name = "vintage",
    remote = "https://github.com/BackendCat/vintage.git",
    tag = "v0.4.2",
)

bazel_dep(name = "passhash")
git_override(
    module_name = "passhash",
    remote = "https://github.com/BackendCat/passhash.git",
    tag = "v1.0.0",
)

bazel_dep(name = "ratchet")
git_override(
    module_name = "ratchet",
    remote = "https://github.com/BackendCat/ratchet.git",
    tag = "v0.4.1",  # e320c70d620b98b5526a4dc93f07e94832b7fdd8
)

bazel_dep(name = "rattle")
local_path_override(
    module_name = "rattle",
    path = ".cache/upstream/rattle",
)
END
cat > BUILD.bazel <<'END'
load("@rattle//bazel:rules.bzl", "rattle_binary")

rattle_binary(
    name = "check",
    deps = ["@vintage//:vintage", "@rattle//library/std"],
)
END
cat > src/main.rt <<'END'
#![targets("x86_64-linux")]

use vintage::{Opener, Identity, Refused};

// A failed transfer must never enter the import queue.
fn ready(file: &[u8], ids: &[Identity]) -> Result<bool, Refused> {
    let (opener, prefix) = Opener::new(ids, 20).push(file)?;
    let end = opener.finish()?;
    Ok(!prefix.bytes.is_empty() || !end.is_empty())
}

#[unconfined]
fn main() -> u8 {
    let policy = vintage::Recipients::Passphrase { passphrase: b"demo".to_vec(), work: 12 };
    let Ok(file) = vintage::encrypt(b"schedule", &policy) else { return 2; };
    let ids = [Identity::Passphrase(b"demo".to_vec())];
    if !matches!(ready(&file, &ids), Ok(true)) { return 3; }
    if ready(b"age-encryption.org/v1\n", &[]).is_ok() { return 1; }
    println!("transfer refused");
    0
}
END
cat > proofs/Lib.antt <<'END'
from RattleGenerated.Prelude use ThisTarget
mod proofs ⦃this_target : ThisTarget⦄ where
pub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic
END
bazel build //:check
"$PWD/bazel-bin/check"
```

Expect `transfer refused` and exit status 0. A nonzero exit means a check or
setup step failed.
