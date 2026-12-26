# vintage

Encrypts files in the format of [age](https://age-encryption.org), in [Rattle](https://github.com/anthropics/rattle): a terminal program and a library. **What you encrypt with a passphrase opens again byte for byte, at any length, and a file is taken for whole only after each tag in it, from the first line to the end, was found right. That is proved.**

[![proved build](https://github.com/BackendCat/vintage/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/vintage/actions/workflows/proved.yml)
[![Rattle at commit 3237c14](https://img.shields.io/badge/Rattle-3237c14-5cc8b8)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
[![platform: x86-64 Linux](https://img.shields.io/badge/platform-x86--64%20Linux-e9a93c)](#install)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

> [!WARNING]
> Nobody has audited this, and Rattle is a research preview. Keep another copy of what you can't lose. That nobody can read a file without the key is [not proved](docs/guarantees.md#what-we-rely-on), here or anywhere: it rests on the ciphers.

**A file encrypted to your public key can come from anybody.** That it opens doesn't say who made it.

Not made or endorsed by the authors of age. Files go both ways between this program, age and [rage](https://github.com/str4d/rage), which are faster, run on more systems and have plugins and SSH keys.

## Example

```text
$ vintage keygen -o key.txt
Public key: age1pq1vyvq4mx5vmc48duf923y3dces0f8wz7ccugdq5y6r2rk0s2lrcasn9t5...
$ vintage --encrypt -i key.txt -o notes.age notes.txt
$ vintage --decrypt -i key.txt notes.age
hello
$ head -c 200 notes.age | vintage --decrypt -i key.txt
vintage: the end is missing: the file was cut
```

| Call | |
|---|---|
| `vintage -r age1pq1... -o FILE.age FILE` | Encrypts to a public key. `-R PATH` takes a file of them, and both can be repeated. |
| `vintage.sh -p -o FILE.age FILE` | Encrypts with a passphrase. [vintage.sh](programs/vintage_cli/vintage.sh) hides what you type. |
| `vintage -d -i key.txt -o FILE FILE.age` | Decrypts. Without `-i`, `vintage.sh -d` asks for the passphrase. |
| `vintage keygen -y key.txt` | Prints the public key. |

`-a` writes text for mail. `--help` has the rest. Options are those of age and age-keygen 1.4.0.

- **With `-o`,** nothing appears under that name until all was checked, and an old file stays until then. A decrypted file is for you alone, unless it replaces one.
- **To a pipe,** each piece of 64 KiB goes out once it was checked, and the end can still be missing. So look at the status:

| Status | |
|---|---|
| 0 | Done. |
| 1 | Refused, and nothing came out. |
| 2 | The call is wrong, and nothing was done. |
| 3 | Something came out, but it is not whole. Throw it away. |

**Keys are post-quantum by default,** as in age 1.4: MLKEM768-X25519. Such a public key has 1959 letters, and age before 1.3 doesn't know it. `keygen -pq=false` makes a short one of the old kind, with a warning at each use.

## The library

From [examples/by_parts](examples/by_parts/src/main.rs):

<!-- example: examples/by_parts/src/main.rs 7-22 -->
```rust
/// Gives each part of the content to `write` as soon as it was checked. The end of the file can still be missing then, so
/// what was written counts only after `Ok`.
fn open_by_parts<'a>(
    parts: impl Iterator<Item = &'a [u8]> + Drop,
    identities: &[Identity],
    mut write: impl FnMut(&[u8]) + Drop,
) -> Result<(), Refused> {
    let mut opener = Opener::new(identities, 20);
    for part in parts {
        let (next, unfinished) = opener.push(part)?;
        write(&unfinished.bytes);
        opener = next;
    }
    write(&opener.finish()?);
    Ok(())
}
```

`encrypt` and `decrypt` take a file as a whole, `Sealer` and `Opener` in parts. An `Opener` can't be dropped: a program that forgets to ask `finish` whether the file was whole doesn't compile. A crash can leave a core file with secrets, so call `prctl_set_dumpable(4, 0)` first, as the program does.

## Install

You need x86-64 Linux with AVX2.

```sh
curl -LO https://github.com/BackendCat/vintage/releases/download/v0.1.0/vintage-0.1.0-linux-x86_64.tar.gz
curl -LO https://github.com/BackendCat/vintage/releases/download/v0.1.0/vintage-0.1.0-linux-x86_64.tar.gz.sha256
sha256sum -c vintage-0.1.0-linux-x86_64.tar.gz.sha256 && tar -xf vintage-0.1.0-linux-x86_64.tar.gz
```

Or build and prove it:

1. Get [Bazelisk](https://bazel.build/install/bazelisk) as `bazel`, and Rattle at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56` in `.cache/upstream`. [rattle-prebuilt](https://github.com/BackendCat/rattle-prebuilt) has it built.
2. `bazel build //programs/vintage_cli`. The program is `bazel-bin/programs/vintage_cli/vintage_cli`.

For the library, copy `.bazelversion` and `.bazelrc` from here, and add this to your `MODULE.bazel`:

```starlark
bazel_dep(name = "vintage")
git_override(
    module_name = "vintage",
    remote = "https://github.com/BackendCat/vintage.git",
    tag = "v0.1.0",
)

bazel_dep(name = "passhash")
git_override(
    module_name = "passhash",
    remote = "https://github.com/BackendCat/passhash.git",
    tag = "v0.2.0",
)

bazel_dep(name = "ratchet")
git_override(
    module_name = "ratchet",
    remote = "https://github.com/BackendCat/ratchet.git",
    tag = "v0.2.0",
)

bazel_dep(name = "rattle")
local_path_override(
    module_name = "rattle",
    path = "/path/to/rattle/rattle",  # the rattle/ folder in the checkout
)
```

Then put `"@vintage//:vintage"` in your `deps`.

## Guarantees

In a build with proofs, AnTT checks without axioms or gaps that:

- **A round trip gives the content back,** in whatever parts it comes. With a passphrase, this needs no premise. With a key, it needs that both sides compute the same shared secret. For X25519 that is true but not proved here, and for ML-KEM it fails once in 2^164.8 files, which would then be refused.
- **`decrypt` gives a content exactly if the file is valid and has this content.** [specs](specs/Lib.antt) says what valid means. That nobody can make a valid file out of a changed one is the promise of the ciphers.
- **What comes out early is the beginning of the content,** also of a file that turns out bad.
- **Each secret that is drawn goes to one place,** so no key meets the same nonce twice, as long as the system's random bytes don't repeat.
- **No input makes it panic,** short of too little memory.

What the terminal program does with files and the screen is tested, not proved. [What vintage promises](docs/guarantees.md) has each promise and what holds it.

## Limits

- **Stricter than age.** A few files that break the format open in age and are refused here. The message says so.
- **Passphrases** by others can cost 1 GiB of memory (2^20 rounds). For more, the refusal names `--max-work-factor N`, up to 24.
- **Slower:** it encrypts and decrypts 230 to 350 MiB/s on a laptop. age is two to three times as fast, and four times when it reads text.
- **No** SSH keys, plugins, or files of keys that are encrypted.
- `kill -9` or a power cut can leave a hidden file `.vintage-...` with decrypted content beside the output.
- Nothing proves that times don't depend on secrets, or that memory is wiped.

## Documentation

- [What vintage promises](docs/guarantees.md)
- [What changed](CHANGELOG.md)
- [How to report a hole](SECURITY.md)
- [How to build, prove and test](CONTRIBUTING.md)

## License

MIT, see [LICENSE](LICENSE). Code by others is in [third_party](third_party/README.md) and names its source, with the notices in `licenses` beside it.
