"""How fast this program, age and rage are, in MiB/s: the best of three runs over a file in memory."""

import os
import time

from kit import AGE, PROGRAM, RAGE, WORK, new_key, run, written

SIZE = 128
keys, recipient = new_key("keys.txt")
file = written("content", os.urandom(SIZE << 20))


def speed(*arguments):
    best = None
    for _ in range(3):
        start = time.monotonic()
        status, _, error = run(*arguments)
        assert status == 0, error
        taken = time.monotonic() - start
        best = min(best or taken, taken)
    return round(SIZE / best)


run(PROGRAM, "-r", recipient, "-o", "binary", file)
run(PROGRAM, "-a", "-r", recipient, "-o", "text", file)
print(f"{'':10}{'encrypt':>10}{'decrypt':>10}{'to text':>10}{'from text':>10}")
for name, program in ("vintage", PROGRAM), ("age", AGE), ("rage", RAGE):
    results = [speed(program, "-r", recipient, "-o", WORK / "out", file), speed(program, "-d", "-i", keys, "-o", WORK / "out", "binary"),
               speed(program, "-a", "-r", recipient, "-o", WORK / "out", file), speed(program, "-d", "-i", keys, "-o", WORK / "out", "text")]
    print(f"{name:10}" + "".join(f"{result:10}" for result in results))
