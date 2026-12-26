# Changelog

## Not released yet

- Reading and writing a secret key no longer depends on its letters by a table or a branch. Before, a program on the same processor that watched the cache could learn
  something about the key while vintage read its file. age has a table there too. Keys, files and calls are the same.
- ML-KEM and SHA-3 now really wipe their buffers. Their source did, but the compiler had left it out for those on the stack. Other secrets still
  stay in memory.
- [What we do not promise](docs/guarantees.md) says what we looked at in the machine code, and what we did not.

## 0.4.1 - 2026-12-26

- Refuse new terminal passphrases of 4095 bytes or more. Linux may have dropped the ending. Opening existing files is unchanged.
- If no key opens a file, name at most eight other kinds of recipients. Listing 100,000 kinds used to take 11 seconds.

## 0.4.0 - 2026-12-26

- Read passphrase-encrypted native identities with `-i` and `keygen -y`. Use vintage.sh for a hidden prompt. Old versions still read the data files.
- Includes the temporary-file and shared library changes listed under 0.3.1.

## 0.3.1 - 2026-12-26

- A file is written without a name until it is whole, if the file system can do that (ext4, XFS, Btrfs, tmpfs). After `kill -9` or a power cut no part of it
  is left, which could hold decrypted content or a key. Up to 0.3.0 a hidden file `.vintage-...` could stay. [Two windows are left](docs/guarantees.md#what-we-do-not-promise):
  file systems that can't do it, and the one step in which a whole file takes the place of an old one.
- The new file is synced once more after it got its name.
- The archive includes the README, its documents and a file to encrypt and read back. Keep vintage.sh beside vintage.
- Vintage and passhash 0.3.0 now share ChaCha20. Use Ratchet 0.4.1 with them.

## 0.3.0 - 2026-12-26

The program is faster. Files, keys, options and statuses are the same as in 0.2.0, and all of its promises stay.

- With four processors, bytes take between a fifth and a tenth of the time of 0.2.0, and with one about a quarter. Writing text takes a quarter too. Reading text is hardly
  faster. [The page of promises](docs/guarantees.md#speed) has numbers against age.
- The program works on a file with up to four threads. `taskset -c 0 vintage ...` keeps it to one, as before.
- ChaCha20 runs on eight blocks at once, and Poly1305 on four. Both keep their contracts, so what was proved of them still is.
- The library has `Sealer::prepare`, `Piece`, `Opener::into_pieces`, `PieceReader`, `Check` and `checked` for programs that use threads of their own. No
  call that was there has changed.
- New tests: what threads could spoil (`tests/workers.py`), and the ciphers against a second implementation (`tests/lanes.py`).

## 0.2.0 - 2026-12-26

The theorems say more. The program does the same as in 0.1.0, and files and keys are the same.

- That both sides of X25519 get the same bytes was taken as given for files to a key, and is proved now. Hybrid keys still need that ML-KEM gives
  both sides the same secret. The all-zero check stays. Neither theorem proves secrecy.
- AnTT callers drop the curve equality from `with_key` and `key_opens`, and `CurveAgrees` from `with_hybrid_key`, `hybrid_opens`, `both_agree` and `can_receive`.
- A program that uses the library has to name ratchet 0.3.0 in its `MODULE.bazel`, where 0.1.0 took 0.2.0.

## 0.1.0 - 2026-12-26

The first version. [docs/guarantees.md](docs/guarantees.md) lists what it promises, and what holds each promise.

- `vintage` encrypts and decrypts files in the format of age, as bytes or as text, with a passphrase or to keys. Its options are those of age
  1.4.0 without `-j`, and `keygen` has those of age-keygen. Its status tells whether an output is as it was (1), written (0, and 4 if a power cut
  may undo it), or to be thrown away (3).
- Keys are for MLKEM768-X25519, which is meant to hold against a quantum computer too. `keygen -pq=false` makes one for X25519 alone.
- The library has `encrypt` and `decrypt` for files as a whole, and `Sealer` and `Opener` for files that come in parts. The compiler refuses a program that forgets the
  end of one.
