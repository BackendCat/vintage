# vintage

Did your encrypted `.age` file arrive in one piece?
`vintage` encrypts [age](https://age-encryption.org) files and reports damage as it decrypts them.

Use the Rattle library with `bazel_dep(name = "vintage")` and the
[overrides and caller](docs/first-use.md). Call `Opener::finish` before accepting even one file.
In that project, `bazel build //:check && "$PWD/bazel-bin/check"` prints `transfer refused`.
Check [what can change](docs/guarantees.md#using-another-release) before updating.

In a proved build, the [Rattle](https://github.com/anthropics/rattle) library accepts a whole file only after checking the header, each chunk and the end with the key.
For inputs below 2^104 bytes, the same passphrase recovers every byte if `most_work` is at least the original `work`.

[![proved build](https://github.com/BackendCat/vintage/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/vintage/actions/workflows/proved.yml)
[![Rattle at commit 3237c14](https://img.shields.io/badge/Rattle-3237c14-5cc8b8)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
[![platform: x86-64-v3 Linux](https://img.shields.io/badge/platform-x86--64--v3%20Linux-e9a93c)](#install)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**Unaudited. Keep another copy.** Rattle is a research preview. Secrecy [rests on the ciphers](docs/guarantees.md#what-we-rely-on).
Anyone can encrypt to your public key. Opening a file does not identify the sender.

## Example

The note opens. Its first 200 bytes alone give `the file was cut`.
**Check the exit status.** A pipe can receive plaintext before an error.

<!-- output of the next script -->
```text
$ ./vintage --decrypt -i key.txt notes.age
hello
$ head -c 200 notes.age | ./vintage --decrypt -i key.txt
vintage: the end is missing: the file was cut
```

The second call [exits 1](#backups-and-other-calls). [Install](#install) makes the key and note.

## Install

You need Linux on an x86-64-v3 processor, which has AVX2: `grep avx2 /proc/cpuinfo` shows it. On any other, each call stops with `Illegal instruction`. In an empty folder, download the program and encrypt a word with a new key.

<!-- script -->
```sh
curl -fLO "https://github.com/BackendCat/vintage/releases/download/v0.4.1/vintage-0.4.1-linux-x86_64.tar.gz{,.sha256}" &&
  sha256sum -c vintage-0.4.1-linux-x86_64.tar.gz.sha256 &&
  tar -xf vintage-0.4.1-linux-x86_64.tar.gz &&
  cd vintage-0.4.1-linux-x86_64 &&
  ./vintage keygen -o key.txt &&
  echo hello | ./vintage --encrypt -i key.txt -o notes.age
```

<!-- output -->
```text
Public key: age1pq1...
```

Now run both calls from the example.

<!-- script -->
```sh
./vintage --decrypt -i key.txt notes.age &&
  head -c 200 notes.age | ./vintage --decrypt -i key.txt
```
<!-- status 1 -->

`sudo install vintage vintage.sh /usr/local/bin/` puts both programs on your path. Whether GitHub built the archive from this repository: `gh attestation verify vintage-0.4.1-linux-x86_64.tar.gz --repo BackendCat/vintage`, in the folder where you began.

Or build and prove it:

1. Get [Bazelisk](https://bazel.build/install/bazelisk) as `bazel`, and Rattle at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56` in `.cache/upstream`. [rattle-prebuilt](https://github.com/BackendCat/rattle-prebuilt) has it built.
2. `bazel build //programs/vintage_cli`. The program is `bazel-bin/programs/vintage_cli/vintage_cli`.

## Backups and other calls

**It encrypts the bytes it gets.** If the program in front of a pipe fails, half a backup becomes a valid file. So:

```bash
#!/bin/bash
set -eo pipefail
umask 077
mkdir .pending                # fails if another run is there
make-backup > .pending/new
vintage -R backup.pub -o .pending/new.age .pending/new
vintage -d -i copy-of-key.txt .pending/new.age | cmp - .pending/new
rm .pending/new
mv -T .pending/new.age backup.age
rmdir .pending
```

Keep it a script: behind `if`, `set -e` does nothing. `make-backup` has to fail with a status, also in its own pipes. If `.pending` is there, a run goes on or was cut: look before deleting it.

| Call | |
|---|---|
| `vintage --encrypt -r age1pq1... -o FILE.age FILE` | Encrypts to a public key. `-R PATH` takes a file of them, and both can be repeated. |
| `vintage.sh -p -o FILE.age FILE` | Encrypts with a passphrase. [vintage.sh](programs/vintage_cli/vintage.sh) hides what you type. |
| `vintage -d -i key.txt -o FILE FILE.age` | Decrypts. Without `-i`, `vintage.sh -d` asks for the passphrase. |
| `vintage keygen -y key.txt` | Prints the public key. |

If your key file has a passphrase, run `vintage.sh -d -i key.age backup.age`.
The terminal asks for the passphrase. The program checks the whole key file in memory
before it uses any key. The same works for `vintage.sh -e -i key.age` and `vintage.sh keygen -y key.age`.
A pipe may supply the encrypted key file with `-i -`. Name the input file in that case.
Type the passphrase at the terminal. Use at most 4094 bytes for a new
passphrase. Linux can silently cut longer lines at 4095 bytes.
Opening existing files has the same limit as before. Only decryption accepts `--max-work-factor`.
Use a separate public key file with `-R` for unattended backups.

`-a` writes text for mail. `--help` has the rest. Options are those of age and age-keygen 1.4.0, without `-j` for plugins.

- **With `-o`,** an old file stays until all was checked.
- **To a pipe,** each piece goes out once it was checked, and the end can be missing. So look at the status:

| Status | |
|---|---|
| 0 | Done. |
| 1 | It failed, and nothing came out. With `-o`, all is as it was. |
| 2 | The call is wrong, and nothing was written. |
| 3, or a signal | What came out may not be whole. Throw it away. |
| 4 | The file is whole, but may not survive a power cut. |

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

`encrypt` and `decrypt` take a file as a whole, `Sealer` and `Opener` in parts, also [on several threads](docs/guarantees.md#pieces-on-several-threads). A program that neither says `finish` nor `abandon` doesn't compile. Save what `finish` returns too. A crash can leave secrets in a core file, so call `prctl_set_dumpable(4, 0)` first.

To use it, copy `.bazelversion` and `.bazelrc` from here, and add this to your `MODULE.bazel`:

```starlark
bazel_dep(name = "vintage")
git_override(
    module_name = "vintage",
    remote = "https://github.com/BackendCat/vintage.git",
    tag = "v0.4.1",
)

bazel_dep(name = "passhash")
git_override(
    module_name = "passhash",
    remote = "https://github.com/BackendCat/passhash.git",
    tag = "v0.3.0",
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
    path = "/path/to/rattle/rattle",  # the rattle/ folder in the checkout
)
```

Then put `"@vintage//:vintage"` in your `deps`.

## Compared to

Not made or endorsed by the authors of age. Files go both ways between it, age 1.4.0 and [rage](https://github.com/str4d/rage) 0.13.0, as tests show.

For daily work take age: far more people use it, and it has more systems, plugins and SSH keys. Take this as a second program whose handling of the format is proved, or for a library in Rattle.

## Guarantees

In a build with proofs, AnTT checks without axioms or gaps that:

- **A round trip gives the content back,** in whatever parts it comes. With a passphrase, this needs only that `most_work` is at least the `work` it was made with. With a key, no earlier stanza may open with it or stop the search with a weak share. Hybrid keys also need ML-KEM to give both sides the same secret.
- **Both sides get the same X25519 bytes.** That holds for ordinary and hybrid keys. Both sides still reject an all-zero result. Agreement says nothing about who else can find the secret.
- **`decrypt` gives a content exactly if the file is valid and has this content.** [specs](specs/Lib.antt) says what valid means.
- **What comes out early is the beginning of the content,** also of a bad file.
- **Each secret that is drawn goes to one place,** so no key meets a nonce twice while the system's random bytes don't repeat.
- **No input makes it panic,** short of too little memory.

What the terminal program does with files, threads and the screen is tested, not proved. [Each promise and what holds it](docs/guarantees.md).

## Limits

- On one shared Linux builder, encrypting 20 GB from a pipe for one recipient took 14 seconds and about 6 MiB for the pipeline. That run used 25 seconds of CPU time.
- **At most 1024 recipients when encrypting.** This keeps the file within the limit of age. A file from rage may have more. Try opening it with its original key.
- **Stricter than age.** A few files that break the format open only there.
- **Passphrases** by others can cost 1 GiB of memory (2^20 rounds), and more with `--max-work-factor N`.
- **Speed:** with four processors, bytes go about as fast as with age, for twice its processor time. With one, age is about one and a half times as fast. It reads text (`-a`) about five times as fast. [Measured](docs/guarantees.md#speed) on one busy laptop.
- **Up to four threads** work on a file. `taskset -c 0 vintage ...` keeps it to one.
- **No** SSH keys or plugins.
- `kill -9` or a power cut leaves no part of a file where the file system knows files without a name, as ext4, XFS, Btrfs and tmpfs do. Elsewhere, such as on NFS, a hidden file `.vintage-...` with decrypted content or a key can stay beside the output. [What is left then](docs/guarantees.md#what-we-do-not-promise).
- Nothing proves that times don't depend on secrets, or that memory is wiped.

## Documentation

- [What vintage promises](docs/guarantees.md)
- [What changed](CHANGELOG.md)
- [How to report a hole](SECURITY.md)
- [How to build, prove and test](CONTRIBUTING.md)

Did it find something, or miss something? [Tell us](https://github.com/BackendCat/vintage/issues)

## License

MIT, see [LICENSE](LICENSE). Code by others is in [third_party](third_party/README.md) and names its source, with the notices in `licenses` beside it.

AI agents (Claude and Codex) wrote the code, the proofs and the texts. [docs/guarantees.md](docs/guarantees.md) says what is proved, what is tested and what is trusted.
