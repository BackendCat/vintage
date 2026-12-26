# Changelog

## Unreleased

- Requires ratchet 0.3.0. Release vintage only after that version is available.
- The round trip for ordinary and hybrid keys now proves X25519 agreement. Drop the curve equality from `with_key`
  and `CurveAgrees` from `with_hybrid_key`. The all-zero check stays. Hybrid keys still need ML-KEM agreement.
  Neither theorem proves secrecy.
## 0.1.0 - 2026-12-26

The first version. [docs/guarantees.md](docs/guarantees.md) lists what it promises, and what holds each promise.

- `vintage` encrypts and decrypts files in the format of age, as bytes or as text, with a passphrase or to keys. Its options are those of age
  1.4.0 without `-j`, and `keygen` has those of age-keygen. Its status tells whether an output is as it was (1), written (0, and 4 if a power cut
  may undo it), or to be thrown away (3).
- Keys are for MLKEM768-X25519, which is meant to hold against a quantum computer too. `keygen -pq=false` makes one for X25519 alone.
- The library has `encrypt` and `decrypt` for files as a whole, and `Sealer` and `Opener` for files that come in parts. The compiler refuses a program that forgets the
  end of one.
