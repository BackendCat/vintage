"""ChaCha20 and Poly1305 against a second implementation, at the lengths and block numbers where the program changes from one
way of working to another: 8 blocks at once, 4 products at once, a block, and what is left. The second one is written from
the text of RFC 8439, for its plainness and not for speed."""

import os
import random
import subprocess

from kit import DRIVER, check, report

SEED = int(os.environ.get("VINTAGE_SEED", random.SystemRandom().getrandbits(32)))
print(f"VINTAGE_SEED={SEED}")
chance = random.Random(SEED)
WORD = 0xFFFFFFFF
QUARTERS = (0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15), (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)


def block(key, number, nonce):
    """RFC 8439, section 2.3."""
    parts = b"expand 32-byte k", key, (number & WORD).to_bytes(4, "little"), nonce
    start = [int.from_bytes(b"".join(parts)[at:at + 4], "little") for at in range(0, 64, 4)]
    state = start[:]
    for _ in range(10):
        for a, b, c, d in QUARTERS:
            for to, by, turned, n in (a, b, d, 16), (c, d, b, 12), (a, b, d, 8), (c, d, b, 7):
                state[to] = state[to] + state[by] & WORD
                mixed = state[turned] ^ state[to]
                state[turned] = (mixed << n | mixed >> 32 - n) & WORD
    return b"".join((x + y & WORD).to_bytes(4, "little") for x, y in zip(state, start))


def chacha20(key, first, nonce, text):
    """Section 2.4, and block numbers start over after 2^32."""
    mask = b"".join(block(key, first + i, nonce) for i in range(-(-len(text) // 64)))[:len(text)]
    return (int.from_bytes(text, "little") ^ int.from_bytes(mask, "little")).to_bytes(len(text), "little")


def poly1305(key, text):
    """Section 2.5."""
    by = int.from_bytes(key[:16], "little") & 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF
    total = 0
    for at in range(0, len(text), 16):
        total = (total + int.from_bytes(text[at:at + 16] + b"\1", "little")) * by % (2**130 - 5)
    return (total + int.from_bytes(key[16:], "little") & 2**128 - 1).to_bytes(16, "little")


def seal(key, nonce, text):
    """Section 2.8, with nothing that is only authenticated."""
    sealed = chacha20(key, 1, nonce, text)
    padded = sealed + bytes(-len(sealed) % 16) + bytes(8) + len(sealed).to_bytes(8, "little")
    return sealed + poly1305(block(key, 0, nonce)[:32], padded)


# A lost digit must not silently shorten a test vector. Only "-" means no bytes.
for malformed in ("f", "", "+f"):
    result = subprocess.run([DRIVER], input=f"poly1305 {'00' * 32} {malformed}\n", capture_output=True, text=True, timeout=10)
    check(f"malformed hex {malformed!r}", (result.returncode != 0, result.stdout), (True, ""))

driver = subprocess.Popen([DRIVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)


def call(*words):
    driver.stdin.write(" ".join(word.hex() or "-" if isinstance(word, bytes) else str(word) for word in words) + "\n")
    driver.stdin.flush()
    kind, *results = driver.stdout.readline().split()
    return kind, *(bytes.fromhex(result.replace("-", "")) for result in results)


def compare(size, first, text=None):
    key, nonce = chance.randbytes(32), chance.randbytes(12)
    text = chance.randbytes(size) if text is None else text
    where = f"{size} bytes from block {first}"
    check(f"ChaCha20, {where}", call("chacha20", key, first, nonce, text) == ("ok", chacha20(key, first, nonce, text)))
    check(f"Poly1305, {where}", call("poly1305", key, text) == ("ok", poly1305(key, text)))


borders = [0, 1, 15, 16, 17, 47, 48, 49, 63, 64, 65, 127, 128, 129, 447, 448, 449, 511, 512, 513, 575, 576, 577, 1023, 1024, 1025, 4095, 4096, 4097]
for size in borders + [chance.randrange(3000) for _ in range(60)]:
    for first in 0, 1, chance.getrandbits(32), *(2**32 - i for i in range(1, 18, 2)):
        compare(size, first)
for size in 65535, 65536, 65537:
    compare(size, 1)
    compare(size, 2**32 - 5)

# The largest limbs: a sum that has to be reduced at the end, and every bit of a product.
for size in 16, 63, 64, 65, 128, 192, 1024, 65536:
    for byte in 0, 0xFF:
        for key in b"\xff" * 32, b"\0" * 32, b"\2" + bytes(31), b"\xff" * 16 + bytes(16), chance.randbytes(32):
            text = bytes([byte]) * size
            check(f"Poly1305, {size} times {byte}, key {key.hex()}", call("poly1305", key, text) == ("ok", poly1305(key, text)))

for size in borders + [65535, 65536]:
    key, nonce, text = chance.randbytes(32), chance.randbytes(12), chance.randbytes(size)
    sealed = seal(key, nonce, text)
    check(f"sealed, {size} bytes", call("seal", key, nonce, text) == ("ok", sealed))
    check(f"opened, {size} bytes", call("open", key, nonce, sealed) == ("ok", text))
    at = chance.randrange(len(sealed))
    damaged = sealed[:at] + bytes([sealed[at] ^ 1 << chance.randrange(8)]) + sealed[at + 1:]
    check(f"damaged at {at} of {size} bytes", call("open", key, nonce, damaged) == ("none",))

driver.stdin.close()
check("the driver ends", driver.wait(), 0)
report("lanes")
