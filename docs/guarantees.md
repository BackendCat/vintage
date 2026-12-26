# What vintage promises

The rows are about version 0.1.0. *Proof*: AnTT checked the contract or theorem that is named, for every input. The terminal program calls the
proved functions and never panics. What it does with files, screen and input is tested, not proved. Tests are in `tests/`, with their section
behind the name.

The proofs say that a file which is taken is right by its tags. They don't say that nobody could forge one, or read it: that is
[left to the ciphers](#what-we-rely-on).

## Promises

**Get a file back**

| Promise | Held by | Where |
|---|---|---|
| What is encrypted with a passphrase opens with it, byte for byte, at every length below 2^104 bytes | proof | `with_passphrase` in `lemmas/RoundTrip.antt` |
| What is encrypted to a key opens with its secret key, if both sides compute the same shared secret and no earlier stanza of the header opens too | proof, with these [two premises](#the-premises-of-a-key); tests for both | `with_key`, `with_hybrid_key`; `compare.py` |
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
| A program that uses the library can't forget the end: an `Opener` that is neither finished nor abandoned doesn't compile | the compiler; a test | `tests/forgets`, `run.sh` |
| A wrong letter in a key is noticed | proof that only what `text` writes is read; how surely, the checksum says: up to 4 wrong letters in a key of the old kind always, more, or any in the long new keys, all but once in a billion | `keys::read`, `read_secret` |
| The message tells apart: damaged, cut, extended, not for these keys, a passphrase that is wrong, or something this program doesn't have. Where two look the same, it names both | tests for the main ones; no proof covers the reasons | `damage.py`, `program.py` |

**Keep a secret**

| Promise | Held by | Where |
|---|---|---|
| Each file has its own key, and no secret is used for two things: the key of the file, the start of its content and each recipient get their own, and each piece its own number | proof that each drawn secret goes to one place; that they differ is the system's work | `encrypt` (`IsEncrypted`, `AreDrawn`) |
| No secret is taken as an argument of the program | there is no option for it | `--help` |
| A passphrase is never typed at a terminal that shows it, is asked for twice for a new file, and is not empty | tests | `program.py`, Passphrases |
| A new file of keys can be read by its owner alone and replaces nothing. A warning comes for one that others can read | tests | `program.py`, Keys |
| A new key is made so that a quantum computer doesn't open the file either, and one of the old kind brings a warning at each use | tests | `program.py`, Keys |
| A crash leaves no core file, and other programs of the user can't read the memory of this one | tests, by whom the kernel lets at the memory | `program.py`, Interrupted |

**Leave other files alone**

| Promise | Held by | Where |
|---|---|---|
| With `-o FILE`, nothing appears under that name before all of it was checked and is on the disk. Until then an old FILE stays as it was | tests | `program.py`, Where the output goes |
| The same if it is refused, the disk is full, or the program is stopped by Ctrl+C, `kill` or a closed terminal. Nothing is left over then | tests; the disk by a limit for the size of files | `program.py`, Where the output goes, Interrupted |
| FILE keeps its owner, group, mode and access list. If the new one can't get them, it is refused | tests for all but the owner, which would need root | `program.py`, Where the output goes |
| A decrypted file that is new can be read and written by its owner alone. Other outputs get the rights that the system gives to new files | tests | the same |
| A link stays a link | tests | the same |
| The input or a file of keys is never taken for the output | tests | `program.py`, The call |

**Know how it ended**

| Promise | Held by | Where |
|---|---|---|
| Status 0: done. 1: refused, and nothing came out. 2: the call is wrong, and nothing was done. 3: something came out, and is not whole | tests | `program.py`, `damage.py`, `vectors.py` |
| No input makes the library or the program panic. The library doesn't run for ever | proof, except where there is too little memory | `#![total]` in `src/lib.rt`, `#![never_panics]` in `main.rt` |
| A file of any size takes less than 8 MiB of memory, apart from a passphrase | tests with 1 GiB | `program.py`, A large file in little memory |
| A file by others costs at most what was allowed: 2 MiB for the header, 2^20 rounds of scrypt (1 GiB of memory) or what `--max-work-factor` says | proof for both limits | `Opener::new`, `push` (`IsCheap`) |

## Together

| Promise | Held by | Where |
|---|---|---|
| A file for several people opens for each of them | tests with two; proof for each one under the premises above | `compare.py` |
| A file of keys with both kinds opens files of both | tests | `program.py`, Keys |
| A file is never encrypted to both kinds at once, since the old one would undo what the new one is for | the type `Recipients`; tests | `src/sealing.rt`; `program.py`, The call |
| Damaged text (`--armor`) is refused like damaged bytes | proof for the parts, tests for the program | `armor::Reader`; `damage.py` |
| A file that breaks the format in a way that age overlooks is refused, and the message says that age may still open it | tests | `vectors.py`, `words.rs` |
| `AGE_PQC_REQUIRED` and `AGE_PQC_WARNINGS` mean here what they mean to age | tests | `program.py`, Keys |

## The premises of a key

A passphrase needs none. For a key, the theorems name what they need as arguments:

- **Both sides of the key agreement get the same secret.** For X25519 that is a fact of mathematics which nobody has proved in AnTT yet (`both_agree`,
  `CurveAgrees`). For ML-KEM-768 it can fail: once in 2^164.8 files, says [FIPS 203](https://doi.org/10.6028/NIST.FIPS.203), table 1. `LatticeAgrees` also
  has that the owner's key passes the standard's check of its own form.
- **No stanza in front of yours opens with your key** (`none_before`). That would be a forged tag.

If one failed, the file would be refused. No other content would come out.

## What we rely on

- **AnTT and Rattle's compiler.** If wrong, the proofs may be, or the program is another one.
- **The definitions in `specs`** are those of the format and its standards. If not, others can't read the files; the tests with age and the vectors look for that.
  Those of ML-KEM, SHA-3 and X25519 are [by others](../third_party/README.md).
- **X25519, ML-KEM, ChaCha20-Poly1305, HKDF, SHA-2, SHA-3 and scrypt.** That nobody opens or forges a file without the key is their promise, and nothing here
  proves it.
- **The system's random bytes.** If they repeat, files give away what is in them.
- **The disk** keeps what it confirmed. If not, a power cut may cost the output.

## What we do not promise

- **Who made a file.** Whoever has your public key can encrypt a file to you. That it opens says nothing about the sender. Sign what matters, for instance with
  `ssh-keygen -Y sign` or minisign.
- **That others don't learn how large a file is, how many can open it, or that it is one.**
- **A way back if the key or the passphrase is lost.** Keep a copy of the key file in another place.
- **That a damaged file can be repaired.** Nothing comes out from the damaged piece on.
- **That the plain file is gone after encrypting.** Nothing is deleted.
- **That a second hard link of a replaced file changes too.** It keeps the old content.
- **Anything after `kill -9` or a power cut**, but this: the output has its old content or all of the new one. A hidden file `.vintage-...` can be left beside it. Delete
  it: it may hold decrypted content.
- **Times and traces.** Nothing proves that the time doesn't depend on a secret, or that a secret is wiped from memory. It can get into the swap.
- **Speed.** Bytes take two to three times as long as in age, and reading text four times. `tests/speed.py` measures it.
- **A passphrase typed safely without `vintage.sh`.** The program can't hide it, so it refuses at a terminal that shows it.
- **SSH keys, plugins, and files of keys that are encrypted.** Use age. For the last, `vintage -d keys.age | vintage -d -i - FILE` works.
- **Any other system than Linux on x86-64.**
