# Changelog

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
