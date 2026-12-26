# vintage

Encrypts files in the format of [age](https://age-encryption.org), in [Rattle](https://github.com/anthropics/rattle): a terminal program and a library. **What the library encrypts with a passphrase opens again byte for byte, at any length below 2^104 bytes, and it takes a file for whole only after every part, from the first line to the end, was checked with the key. That is proved.**

[![proved build](https://github.com/BackendCat/vintage/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/vintage/actions/workflows/proved.yml)
[![Rattle at commit 3237c14](https://img.shields.io/badge/Rattle-3237c14-5cc8b8)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
[![platform: x86-64 Linux](https://img.shields.io/badge/platform-x86--64%20Linux-e9a93c)](#install)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

> [!WARNING]
> Nobody has audited this, and Rattle is a research preview. Keep another copy of what you can't lose. That nobody can read a file without the key is [not proved](docs/guarantees.md#what-we-rely-on), here or anywhere: it rests on the ciphers.

**A file encrypted to your public key can come from anybody.** That it opens doesn't say who made it.

Not made or endorsed by the authors of age. Files go both ways between this program, age and [rage](https://github.com/str4d/rage), tested with age 1.4.0 and rage 0.13.0.

**Which one?** For daily work take age: far more people use it, it is faster, and it has more systems, plugins and SSH keys. Take this for a second reader and writer whose handling of the format is proved, or for a library in Rattle.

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

**It encrypts the bytes it gets.** If the program in front of it fails, the pipe just ends, and half a backup becomes a valid file. So:

```sh
set -eo pipefail
make-backup > new                                # stops here if it fails
vintage -R backup.pub -o new.age new             # a new name, not the old backup
vintage -d -i copy-of-key.txt new.age | cmp - new
mv new.age backup.age                            # only now drop the old one
rm new                                           # it is not encrypted
```

| Call | |
|---|---|
| `vintage -r age1pq1... -o FILE.age FILE` | Encrypts to a public key. `-R PATH` takes a file of them, and both can be repeated. |
| `vintage.sh -p -o FILE.age FILE` | Encrypts with a passphrase, and nobody else can open it. [vintage.sh](programs/vintage_cli/vintage.sh) hides what you type. |
| `vintage -d -i key.txt -o FILE FILE.age` | Decrypts. Without `-i`, `vintage.sh -d` asks for the passphrase. |
| `vintage keygen -y key.txt` | Prints the public key. |

`-a` writes text for mail. `--help` has the rest. Options are those of age and age-keygen 1.4.0, without `-j` for plugins.

- **With `-o`,** an old file stays until all was checked. A new decrypted file is for you alone.
- **To a pipe,** each piece of 64 KiB goes out once it was checked, and the end can be missing. So look at the status:

| Status | |
|---|---|
| 0 | Done. |
| 1 | It failed, and nothing came out, unless the message says that the file is there. |
| 2 | The call is wrong, and nothing was written. |
| 3 | What came out may not be whole. Throw it away. |

If a signal ended it, use nothing of what came.

**Keys are post-quantum by default,** as in age 1.4: MLKEM768-X25519. Such a public key has 1959 letters, and age before 1.3 doesn't know it. `keygen -pq=false` makes a short, old one.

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

`encrypt` and `decrypt` take a file as a whole, `Sealer` and `Opener` in parts. A program that neither says `finish` nor `abandon` doesn't compile. Save the bytes that `finish` returns too, and look whether each write worked. A crash can leave secrets in a core file, so call `prctl_set_dumpable(4, 0)` first, as the program does.

## Install

You need x86-64 Linux with AVX2.

```sh
curl -LO https://github.com/BackendCat/vintage/releases/download/v0.1.0/vintage-0.1.0-linux-x86_64.tar.gz
curl -LO https://github.com/BackendCat/vintage/releases/download/v0.1.0/vintage-0.1.0-linux-x86_64.tar.gz.sha256
sha256sum -c vintage-0.1.0-linux-x86_64.tar.gz.sha256 && tar -xf vintage-0.1.0-linux-x86_64.tar.gz
```

Whether GitHub built it from this repository: `gh attestation verify vintage-0.1.0-linux-x86_64.tar.gz --repo BackendCat/vintage`.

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

- **A round trip gives the content back,** in whatever parts it comes. With a passphrase, this needs only that `most_work` is at least the `work` it was made with. With a key, it needs that both sides compute the same shared secret, and that no part in front of yours opens with your key. The first is true for X25519 but not proved here, and fails for ML-KEM once in 2^164.8 files.
- **`decrypt` gives a content exactly if the file is valid and has this content.** [specs](specs/Lib.antt) says what valid means.
- **What comes out early is the beginning of the content,** also of a bad file.
- **Each secret that is drawn goes to one place,** so no key meets a nonce twice while the system's random bytes don't repeat.
- **No input makes it panic,** short of too little memory.

What the terminal program does with files and the screen is tested, not proved. [Each promise and what holds it](docs/guarantees.md).

## Limits

- **At most 1024 recipients** for a file, since age reads no more.
- **Stricter than age.** A few files that break the format open only there.
- **Passphrases** by others can cost 1 GiB of memory (2^20 rounds), and more with `--max-work-factor N`.
- **Slower:** about 260 MiB/s on a laptop, and 60 to 75 when it reads text. age is about four times as fast, and rage three times.
- **No** SSH keys, plugins, or files of keys that are encrypted.
- `kill -9` or a power cut can leave a hidden file `.vintage-...` with decrypted content or a key beside the output.
- Nothing proves that times don't depend on secrets, or that memory is wiped.

## Documentation

- [What vintage promises](docs/guarantees.md)
- [What changed](CHANGELOG.md)
- [How to report a hole](SECURITY.md)
- [How to build, prove and test](CONTRIBUTING.md)

## License

MIT, see [LICENSE](LICENSE). Code by others is in [third_party](third_party/README.md) and names its source, with the notices in `licenses` beside it.
