"""Compare two builds of tests/driver, including batches across the counter wrap."""

import random
import subprocess
import sys


def call(driver, *words):
    driver.stdin.write(b" ".join(words) + b"\n")
    driver.stdin.flush()
    answer = driver.stdout.readline()
    if not answer.startswith(b"ok "):
        raise ValueError(f"{words[0]} gave {answer[:40]}")
    return answer[3:].strip()


def compare(old, new, seed):
    chance = random.Random(seed)
    lengths = list(range(1026)) * 9 + list(range(65536 - 383, 65536 + 383))
    chance.shuffle(lengths)
    for i, size in enumerate(lengths):
        key = chance.randbytes(32).hex().encode()
        nonce = chance.randbytes(12).hex().encode()
        text = chance.randbytes(size).hex().encode() or b"-"
        counter = chance.choice([0, 1, chance.getrandbits(32), 2**32 - chance.randint(1, 8)])
        for words in ((b"chacha20", key, str(counter).encode(), nonce, text),
                      (b"poly1305", key, text), (b"seal", key, nonce, text)):
            reference = call(old, *words)
            if call(new, *words) != reference:
                raise ValueError(f"{words[0]} mismatch at message {i}, length {size}")
        for driver in (old, new):
            if call(driver, b"open", key, nonce, reference) != text:
                raise ValueError(f"open mismatch at message {i}, length {size}")
    print(f"{len(lengths)} messages matched, seed {seed}")


def run(program):
    return subprocess.Popen([program], stdin=subprocess.PIPE, stdout=subprocess.PIPE)


if __name__ == "__main__":
    with run(sys.argv[1]) as old, run(sys.argv[2]) as new:
        compare(old, new, 2612)
    if old.returncode or new.returncode:
        raise SystemExit("driver failed")
