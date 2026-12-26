# What is copied, and from where

## rattle-sha3 and rattle-mlkem

- Sources: https://github.com/mikekelly/rattle-sha3, commit 74185faa48d67e42f3b32d1404e2fdb7fa183626, and
  https://github.com/mikekelly/rattle-mlkem, commit fbf0383b2637807169bbbc6c19354f45c2ae088e.
- MIT. Both port Microsoft's SymCrypt, which is MIT too, and their specifications transliterate SymCrypt's. `LICENSE`, `NOTICE` and
  `symcrypt/LICENSE` in each folder are their own.
- What they are for: ML-KEM-768 of FIPS 203, and SHA-3 and SHAKE of FIPS 202, for the keys of the kind `mlkem768x25519`. A reader has
  to trust `rattle-sha3/fips202/specs/Fips202.antt` and `rattle-mlkem/fips203/specs/Fips203.antt` like our own specifications.
- Read whole before they were copied: no axiom, no hole, no unsafe code and no unproved target.
- Changed: the paths in the `BUILD.bazel` files, and `specs/Allows.antt` in `keccak`, `sha3` and `mlkem`, which is ours, with its line in
  `specs/Lib.antt`. It promises that the calls have no effects, which total callers need.
- Also changed: `wipe_slice` and its two siblings in `mlkem/src/common.rt`, and `wipe` in `sha3/src/sponge.rt`, end with a `black_box`. Without
  it the compiler left out what is never read again: the message and the shared secret of a decapsulation stayed on the stack.
- Left out: tests, test vectors and known answers. `tests/blocks.py` runs NIST's vectors and those of Wycheproof against the copy.
- What their contracts leave open: that a decapsulated secret is the encapsulated one. FIPS 203 itself has a chance of failure, 2^-164.8 for
  ML-KEM-768. `hybrid/specs/Lib.antt` names it as a premise, `LatticeAgrees`.
- `NOTICE` and `PORTING.md` name files that are not copied. The licence of SymCrypt that `NOTICE` puts in `third_party/symcrypt` is in `symcrypt`.

## rattle-x25519mlkem768

- [Mike Kelly's Mlkem.antt](https://github.com/mikekelly/rattle-x25519mlkem768/blob/c8c8d2d246a15495bbecc78ee3558d9aa4800c10/x25519mlkem768/lemmas/Mlkem.antt)
  supplies the key checks in `hybrid/lemmas/Generated.antt`. [MIT licence](rattle-x25519mlkem768.LICENSE).
- Only the proofs for generated keys and their dependencies are included.
  The encoding lengths use our existing proofs from `hybrid/lemmas/Lengths.antt`.
