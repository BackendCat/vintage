# What vintage promises

The rows are about version 0.4.2. *Proof*: AnTT checked the contract or theorem that is named, for every input. The terminal program calls the
proved functions and never panics. What it does with files, threads, screen and input is tested, not proved. Tests are in `tests/`, with their section
behind the name.

The proofs say that a file which is taken is right by its tags. They don't say that nobody could forge one, or read it: that is
[left to the ciphers](#what-we-rely-on).

## Promises

**Get a file back**

| Promise | Held by | Where |
|---|---|---|
| What is encrypted with a passphrase opens with it, byte for byte, at every length below 2^104 bytes, if `most_work` is at least the `work` | proof | `with_passphrase` in `lemmas/RoundTrip.antt` |
| What is encrypted to a key opens with its secret key if no earlier stanza opens or stops the search with a weak share. Hybrid keys also need ML-KEM agreement | proof with [these premises](#the-premises-of-a-key), tests | `with_key`, `with_hybrid_key`, `compare.py` |
| It makes no difference in which parts a file or a content comes | proof | `Sealer::push`, `Opener::push`, `finish`; `compare.py: in_parts` |
| A file that is valid within the limits is taken: `decrypt` gives a content exactly if the file is valid and has this content | proof | `decrypt` (`IsReadable` in `specs/Lib.antt`) |
| age 1.4.0 and rage 0.13.0 read what this program writes, and the other way round, as bytes and as text, for both kinds of keys | tests at 63 sizes, 25 of them by chance; a passphrase at one size and only with age | `compare.py` |
| All 147 vectors of age's test suite end as they have to | tests | `vectors.py` |

**Notice what is wrong**

| Promise | Held by | Where |
|---|---|---|
| A file is taken for whole only if the code of its header and the tag of each piece are right, the pieces are in order, and the last one says that it is the last | proof | `decrypt`, `finish` (`IsReadable`) |
| So a file that was changed, cut, extended, or put together from others is refused | [the ciphers](#what-we-rely-on), since a forged tag would pass; tests with 2,700 damaged files | `damage.py` |
| What comes out before the end was seen is the beginning of the content, also if the file turns out to be bad later: each byte was in its place in a piece with the right tag | proof | `Opener::push` (`HasCome`), `begins_a_valid_file` in `lemmas/Beginning.antt`; `damage.py` |
| A program that uses the library can't forget the end: a `Sealer` or an `Opener` that is neither finished nor abandoned doesn't compile | the compiler; tests | `tests/forgets`, `run.sh` |
| A wrong letter in a key is noticed | proof that only what `text` writes is read; how surely, the checksum says: up to 4 wrong letters in a key of the old kind always, more, or any in the long new keys, all but once in a billion | `vintage_keys::read`, `read_secret` |
| The message tells apart: damaged, cut, extended, not for these keys, a passphrase that is wrong, or something this program doesn't have. Where two look the same, it names both | tests for the main ones; no proof covers the reasons | `damage.py`, `program.py` |

**Work on several pieces at once**

| Promise | Held by | Where |
|---|---|---|
| The program gives the pieces out in their order, each only after it and all before it were checked. The first one that is damaged ends it, and nothing behind that comes out | proof for each piece (`checked`, `last_piece`, [Deferred.antt](../payload/lemmas/Deferred.antt)); tests for the order | `workers.py`, `damage.py` |
| If the system gives fewer threads than asked for, or none, all is the same but slower. There are at most four, and one if there is one processor | tests | `workers.py`, Fewer threads |
| While the input waits, all pieces that are whole come out. So a program that waits for them before it sends more goes on | tests | `workers.py`, Fewer threads |
| A signal, a full disk or a reader that goes away ends it also while threads are at work, with the same status and nothing left over | tests | `workers.py` |

**Keep a secret**

| Promise | Held by | Where |
|---|---|---|
| Each file has its own key, and no secret is used for two things: the key of the file, the start of its content and each recipient get their own, and each piece its own number | proof that each drawn secret goes to one place; that they differ is the system's work | `encrypt` (`IsEncrypted`, `AreDrawn`) |
| A passphrase-protected identity list is opened in full before any key is used. A late error leaves an old output alone. | tests | `locked.py` |
| No secret is taken as an argument of the program | there is no option for it | `--help` |
| `keygen -o` and `keygen -y -o` give a file its name only when it is whole and on the disk, for its owner alone from the first step on. It replaces nothing, and where the file system can't make sure of that, no file gets the name | tests that stop the program, or let the system fail, at each step | `steps.py` |
| A passphrase that the terminal showed is refused: the program looks before it asks and behind each line. For a new file it is asked for twice and is not empty | tests | `passphrases.py` |
| A message never repeats what stands behind `AGE-SECRET-KEY-` or `AGE-PLUGIN-`, wherever that was given | tests | `program.py`, A secret key where it doesn't belong |
| A warning comes for a file of keys that others can read, also if `keygen > FILE` writes it | tests | `program.py`, Keys; `outputs.py`, Others may read a new key |
| `keygen` makes keys for MLKEM768-X25519, which is [meant to](#what-we-rely-on) hold against a quantum computer too. Encrypting or decrypting with one of the old kind brings a warning | tests | `program.py`, Keys |
| The CLI requests that Linux disable core dumps and refuses to continue if the request fails | source inspection for refusal and tests of process memory permissions | `outputs.py`, Interrupted |

**Leave other files alone** (FILE is a regular file, or not there yet; a pipe or a device behind `-o` is a stream)

| Promise | Held by | Where |
|---|---|---|
| With `-o FILE`, nothing appears under that name before all of it was checked and is on the disk. Until then an old FILE stays as it was | tests | `outputs.py`, Where the output goes |
| The same if it is refused, the disk is full, a limit for the size of files is reached (`ulimit -f`), or the program is stopped by Ctrl+C, `kill`, a closed terminal, SIGUSR1 or SIGUSR2. Nothing is left over then, or the message names the hidden file that can't be removed | tests; the full disk by that limit and by a write that fails | `outputs.py`, Where the output goes, Interrupted; `steps.py` |
| Wherever the program is killed, the output has its old content or all of the new one | tests that kill it at each step, and lives by chance; not a power cut | `steps.py`; `lives.py` |
| If the file system has files without a name, no part of a file is left over then. A whole one can be, but only if FILE was there before: it has a hidden name for the one step in which it takes the place of the old one | the same | the same |
| If the folder, or the file under its new name, can't be synced, the new file is there and whole, and the status is 4: it may not survive a power cut | tests | `steps.py`; `outputs.py`, Where the output goes |
| A signal that is ignored when the program starts, as by `nohup`, doesn't stop it, if `/proc` is there to tell | tests | `outputs.py`, Interrupted |
| A FILE that is replaced keeps its owner, its group, what each may read, write and execute, and its access list. If the new one can't get them, it is refused | tests for all but the owner, which would need root | `outputs.py`, Where the output goes |
| A decrypted file that is new can be read and written by its owner alone. Other outputs get the rights that the system gives to new files | tests | the same |
| A link stays a link | tests | the same |
| No file is written that is also read: not the input and no file of keys, whether by another name, a link, `-`, `<`, `>` or `>>` | tests | `outputs.py`, A file that is read is never written |
| If nothing has the name when the output is opened, nothing is replaced: a file that appears later stays, and the new one is refused. The output is opened after the keys were read, and for decrypting after the header | tests; on a file system without such a step, such as NFS, a moment is left | `outputs.py`, Interrupted |
| `keygen` replaces no file, neither by new keys nor by public ones | tests | `program.py`, Keys |

**Know how it ended**

| Promise | Held by | Where |
|---|---|---|
| Status 0: done, and a regular file of `-o` is on the disk. 1: it failed, nothing came out, and under the name of `-o` all is as it was. 2: the call is wrong, and nothing was written, though the input may have been read. 3: what went to a pipe, a device or behind `>` may not be whole, or may be nothing at all. 4: the file of `-o` is written and whole, but may not survive a power cut | tests | `program.py`, `outputs.py`, `steps.py`, `damage.py`, `vectors.py` |
| The standard input is never read for two things. What would come second would be empty | tests | `program.py`, The call |
| If the standard input, output or error is closed, nothing is done: status 2. Else a message could get into a file | tests | `outputs.py`, A closed descriptor |
| A message shows a control character of a name or a file as `?`, so it can't change what the terminal shows | tests | `program.py`, The call |
| No input makes the library or the program panic. Library calls terminate, except that `Sealer::new` and `encrypt` may wait for randomness | proof, except where there is too little memory | `#![total]` in `src/lib.rt`, exceptions in `src/sealing.rt` including the private `draw`, `#![never_panics]` in `main.rt` |
| The size of a content doesn't matter for the memory: 1 GiB for one recipient takes less than 8 MiB. Recipients, files of keys (up to 16 MiB each), the header and a passphrase take more: less than 16 MiB for 1024 recipients in a file without comments, 256 MiB for a passphrase | tests, but for the files of keys and the passphrase | `large.py` |
| An accepted file has at most 2 MiB of header and a scrypt work factor at most the supplied limit, capped at 24 | proof for acceptance. The program defaults to 20. The proof does not count work or memory used | `Opener::new`, `push` (`IsCheap`) |

## Together

| Promise | Held by | Where |
|---|---|---|
| A file for several people opens for each of them | tests with two; proof for each one under the premises above | `compare.py` |
| A file is for 1024 recipients at most, since age reads no more. More are refused before anything is written | proof that both library calls terminate with `TooMany` and no system calls above 1024, tests of the program's output at 1024 and 1025 | `Sealer::new`, `encrypt` (`total_if`, `excess`, `io`); `program.py`, Many recipients |
| `-e -i FILE` encrypts to every key in FILE of secret keys. No date in it counts | tests with two | `program.py`, Keys |
| A file of keys with both kinds opens files of both | tests | `program.py`, Keys |
| A file is never encrypted to both kinds at once, since the old one would undo what the new one is for | the type `Recipients`; tests | `src/sealing.rt`; `program.py`, The call |
| Damaged text (`--armor`) is refused like damaged bytes | proof for the parts, tests for the program | `armor::Reader`; `damage.py` |
| A file that breaks the format in a way that age overlooks is refused, and the message says that age may still open it | tests | `vectors.py`, `words.rs` |
| `AGE_PQC_REQUIRED` and `AGE_PQC_WARNINGS` mean here what they mean to age | tests | `program.py`, Keys |

## Pieces on several threads

A program that uses the library can do the same. `push` and `finish` need none of this.

- **To encrypt,** give `Sealer::prepare` at most 65536 bytes at a time. Call `seal` on each `Piece` that it returns, on any thread. Write the results in
  order, and behind them what `finish` returns.
- **To decrypt,** `Opener::into_pieces` gives a `PieceReader` once the header and the nonce are in. Give its `prepare` at most 65536 bytes at a time, and call
  `checked` on each `Check` that it returns. Give a result out only after all before it were `Ok`. After the first `Err`, throw the others away and `abandon`
  the reader.
- **Count them.** The compiler doesn't notice a `Piece` or a `Check` that is lost. `last_piece` looks at the last piece alone, so its `Ok` says nothing of a
  check that was skipped.

[Deferred.antt](../payload/lemmas/Deferred.antt) proves that these steps, taken in order, give what `push` gives.

## Speed

512 MiB from file to file in memory, in MiB/s: the best of ten runs (six for reading text), and the median behind it. The laptop, with an Intel Core Ultra 9
285H, had other work to do, so the numbers differ much from run to run.

| | vintage | age 1.4.0 |
|---|---|---|
| Encrypt, one processor | 1042, 1013 | 1575, 1226 |
| Encrypt, four processors | 2057, 1172 | 1618, 1513 |
| Decrypt, one processor | 1049, 906 | 1559, 1472 |
| Decrypt, four processors | 2212, 1796 | 1622, 1582 |
| Encrypt to text, one processor | 560, 517 | 659, 600 |
| Encrypt to text, four processors | 771, 715 | 673, 393 |
| Decrypt from text, one processor | 82, 68 | 437, 392 |
| Decrypt from text, four processors | 75, 68 | 456, 338 |

On four processors, vintage takes about twice the processor time of age. A disk or a network that is slower than this hides the difference. A busy server with
32 processors (AMD EPYC 9575F), through pipes, gave medians of 2345 against 1584 to encrypt and 2700 against 1567 to decrypt.

The program takes a thread for each processor that it may run on, up to three beside the first. It doesn't look at the quota of a container: there it is not
faster than its share, and nothing else changes. `taskset -c 0 vintage ...` keeps it to one thread, and takes the least processor time.

## The premises of a key

A passphrase needs one: whoever opens the file allows as much work as it was made with (`most_work` is at least `work`). The program makes files with 18 and
opens up to 20. For a key, the theorems name what they need as arguments:

- **For hybrid keys only, ML-KEM-768 decapsulation returns the sender's secret** (`LatticeAgrees`).
  [FIPS 203](https://doi.org/10.6028/NIST.FIPS.203), table 1, gives the failure probability as 2^-164.8.
- **The reader reaches your stanza** (`none_before`). No earlier stanza may open with your key or fail the share checks.
  [OpensNone](../recipients/specs/Lib.antt) includes `IsNotWeak` for X25519 and `IsReceivable` for hybrid keys.
  If a key was given twice, take the first of its stanzas.

Without them the theorems say nothing. What `decrypt` gives is the content of a valid file all the same.

For ordinary and hybrid keys, the sender and owner get the same X25519 bytes.
Ratchet's `curve/laws` proves this for the RFC function in the contracts.
See `key_opens` in [Wrapping.antt](../recipients/lemmas/Wrapping.antt) and `both_agree` in [Agreement.antt](../hybrid/lemmas/Agreement.antt).
Both sides still reject an all-zero result. Agreement alone cannot tell us who else can find the secret.

Each key pair of ML-KEM passes both checks of the standard, for every seed: `generated_accepted` and `generated_public_checked` in
[Agreement.antt](../hybrid/lemmas/Agreement.antt), with a proof [by Mike Kelly](../third_party/README.md).

## What we rely on

- **AnTT and Rattle's compiler.** If wrong, so may be the proofs or the program.
- **The definitions in `specs`** are those of the format and its standards. The tests with age and the
  vectors look for that. Those of ML-KEM, SHA-3 and X25519 are [by others](../third_party/README.md).
- **X25519, ML-KEM, ChaCha20-Poly1305, HKDF, SHA-2, SHA-3 and scrypt.** That nobody opens or forges a file without the key is their promise, and nothing here
  proves it.
- **The system's random bytes.** If they repeat, files give away their content.
- **The disk** keeps what it confirmed.
- **What Rattle assumes:** its models of Linux and of an x86-64-v3 processor, and the contracts of its standard library, are right. Descriptors 0, 1 and 2 are open
  when the program starts. No other program changes its memory, and it opens no special file such as its own memory in `/proc`. Rattle's
  [threat model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) has the whole list.

## What we do not promise

About backups:

- **That the input was whole.** If the program in front of the pipe fails, half the content, or none, becomes a valid file. `pipefail` tells
  of it too late for an old file under the same name. So do as the script in the README. A power cut can undo its last step.
- **That a file is the newest.** Of two calls that replace one file, the last to rename wins. They can have read before, or end, in another order.
- **A way back if the key or the passphrase is lost.** Keep each secret key as long as there is a file for it, and try a copy of a new one on the other computer
  before you encrypt to it. New files need only the public keys in use (`-R`).
- **That a passphrase works everywhere.** It needs a terminal, 256 MiB, and `--max-work-factor` 18 or more.
- **That a damaged file can be repaired.**

About files:

- **Who made a file.** Whoever has your public key can encrypt a file to you. Sign what matters, as with `ssh-keygen -Y sign`.
- **That nobody learns how large a file is, how many can open it, or that it is one.**
- **That the plain file is gone after encrypting,** or that its name, dates and rights are kept.
- **That the hidden file is private.** Whoever may read an old FILE can read the new one before its end was checked.
- **Permission to give a file its name.** If the system permits creation but forbids hard links, writing an unnamed file can fail at the last step. Check the exit status. The old file stays.
- **That a replaced file keeps more than its rights.** Dates, extended attributes and special bits (setuid) go. A second hard link keeps the old content.
- **An old file behind `>`.** The shell empties it first.
- **A file of keys behind a pipe.** `cat key.txt | vintage keygen -y > key.txt` loses it.
- **That a content does no harm,** for instance to what a terminal shows.
- **That nothing is left after `kill -9`, a power cut, too little memory, or a signal that isn't named above** (such as SIGALRM). Two windows are left. If the
  file system has no files without a name (`O_TMPFILE`; NFS has none), or `/proc` is not there, a hidden file `.vintage-...` holds what was written so far.
  And if an old FILE is replaced, the new one has such a name for a moment when it is whole, since Linux can't put a file without a name in the place of
  another one. Delete what is left: it may hold decrypted content or a secret key.

About the program:

- **Constant time or complete erasure.** The earlier runs listed in `tests/secret_time.txt` found no unlisted dependence on marked keys in branches,
  addresses or divisions with Rattle 3237c14 on x86-64 with AVX2. They did not cover passphrases or encrypted identity files.
  scrypt uses password-dependent memory access. The ML-KEM and SHA-3 code clears selected buffers. Other copies can remain in memory or swap.
- **Speed.** [One laptop](#speed) says little about another machine.
- **A passphrase typed safely without `vintage.sh`.** The program refuses at a terminal that shows it. One `vintage.sh` runs at a terminal at a time, if the system
  has `ps` and `flock`. A `kill` for the script alone counts only once the line is typed.
- **SSH keys and plugins.** Use age. A native identity file can have one layer of age passphrase encryption, binary or armored. The 16 MiB limit includes the wrapper. Each locked file prompts separately, in argument order. Decryption uses `--max-work-factor`. Encryption and `keygen -y` use the default limit of 20.
- **Any other system than Linux on x86-64.**

## Rebuilding a release

In a source checkout on Linux x86-64 with Bazelisk as bazel, Git, curl, zstd, GNU tar, gzip and a C toolchain, `tools/rebuild.sh vX.Y.Z` fetches the tag, checks the pinned Rattle compiler package, builds the program and compares the whole archive byte for byte with the download.

Allow about half an hour and 9 GB free in `TMPDIR` for a rebuild. This estimate comes from one DKIM rebuild.

## Using another release

The [caller](first-use.md) pins v0.4.2. Within 0.x, public types, error cases
and proof imports may change between minor releases. Rebuild the caller
and its proofs before upgrading. Check any file compatibility promises
separately.
