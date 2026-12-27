# Contributing

## Before a change

- Open an issue first for a change of a promise: a clause in a `src/` folder, or a definition in a `specs/` folder. A weaker clause, or a
  precondition, breaks callers' proofs. A stronger clause breaks none.
- What age writes is read. What age doesn't read isn't written.
- No text may sound as if secrecy, or that nobody can forge a file, were proved.
- A new feature gets rows in [docs/guarantees.md](docs/guarantees.md), and is held against each row that is there. A row gets weaker only with a line in the
  changelog.

## Setting up

You need x86-64 Linux with AVX2, [Bazelisk](https://bazel.build/install/bazelisk) as `bazel`, a C compiler, Python 3.14, `setfacl` and `strace`. Rattle has to
be in `.cache/upstream`, at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56` and with its compiler in `rattle/build/rattle`.
[rattle-prebuilt](https://github.com/BackendCat/rattle-prebuilt#on-your-computer) says how to unpack one that is already built.

## Checks

```sh
bazel build //...                 # with all proofs
PASSHASH="$(bazel info output_base)/external/passhash+" tests/refused/code.sh  # includes ChaCha20
python3 tests/readme.py           # the README shows its example as the file has it
```

`tests/secret_time.txt` lists where the machine code may depend on a secret, and why. A script of [passhash](https://github.com/BackendCat/passhash) checks it, with
`valgrind`, `gdb` and `objdump`: `python3 PASSHASH/tests/secret_time.py tests/secret_time.txt bazel-bin/programs/vintage_cli/vintage_cli`.

The tests run a build without proofs. They need Rattle's library, compiled once, the sources of passhash and ratchet, and what they compare with:

```sh
(cd .cache/upstream/rattle && bazel build --output_groups=code //library/{core,os,access,heap,global,alloc,std})
git clone --branch v1.0.0 https://github.com/BackendCat/passhash.git .cache/passhash
git clone --branch v0.4.1 https://github.com/BackendCat/ratchet.git .cache/ratchet
tests/fetch.sh                    # age, rage and published vectors, each with its hash, into .cache/tools
tests/run.sh
```

- `tests/blocks.py` holds the ciphers and key agreements against vectors of RFC 8439, Wycheproof, NIST and the HPKE drafts.
- `tests/lanes.py` holds ChaCha20 and Poly1305 against a second implementation, at the lengths and block numbers where the code changes its way.
- `tests/vectors.py` runs age's own test suite.
- `tests/compare.py` encrypts with this program, age and rage, and decrypts with each other.
- `tests/damage.py` changes, cuts and rearranges files.
- `tests/workers.py` looks at what threads could spoil: order, errors in the middle, signals, and too few threads or too little memory.
- `tests/program.py` runs the terminal program: calls, messages and keys.
- `tests/passphrases.py` types passphrases at a terminal.
- `tests/outputs.py` looks at files: what is written and what stays, also after a signal or with a closed descriptor.
- `tests/steps.py` stops the program, or lets the system fail, at each single step of writing a file.
- `tests/locked.py` reads binary and armored passphrase-protected lists and checks failure before output. `tests/refused/locked.py` plants six faults in copies of the CLI.
- `tests/lives.py [SEED [LIVES [OLDER]]]` plays the life of a folder by chance: calls side by side, killed, interrupted or out of room, with an older release now
  and then. `tests/refused/lives.py` plants bugs that it has to find. The last one shows only where the file system has no files without a name.
- `tests/backup.py` runs the script for backups that the README shows, and cuts it behind each of its steps.
- `tests/large.py` sends 1 GiB through little memory.
- `tests/ordered.py OLD_PROGRAM` and `tests/differential.py OLD_DRIVER NEW_DRIVER` compare with an earlier build, and `tests/speed.py` measures against
  age and rage. They aren't part of `tests/run.sh`.

`tests/run.sh` runs them side by side. Each says how many checks it ran. `VINTAGE_SEED` repeats a run. Never put a real key or a real file into a test or an issue.

## A release

`tools/release.sh VERSION` builds the program with all proofs and packs it with its wrapper and all licences. It publishes nothing.

## Rules

- A new function gets its `requires` and `ensures`. The library is `#![total]`: no `partial`, no `unproved`.
- A proof has no hole (`?`) and no `axiom`. A premise is an argument of the theorem, and stands in [docs/guarantees.md](docs/guarantees.md#the-premises-of-a-key).
- A new planted bug is a patch in `tests/refused/code/PACKAGE/`, with a text that the refusal has to say.
- A definition follows its standard, and names the section. Code that is ported names its source and commit, and its licence is beside it.
- Comments say why, not what. Text in code and documents is plain ASCII, except for AnTT's own symbols and real output.
