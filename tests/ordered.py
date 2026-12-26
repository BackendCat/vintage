"""Check committed prefixes against an old executable and stop a pipe between pieces."""

import os
import random
import select
import subprocess
import sys
import time
from pathlib import Path

from kit import AGE, ENVIRONMENT, PROGRAM, WORK, check, new_key, report, run

old = Path(sys.argv[1]).resolve()
identity, recipient = new_key("ordered.key")
piece = 65536
sealed = piece + 16
content = random.Random(2612).randbytes(piece * 9 + 483)
status, file, message = run(AGE, "-r", recipient, given=content)
assert status == 0, message
start = len(file) - len(content) - 10 * 16


def compare(name, data):
    for kind in ("pipe", "file"):
        def read(executable):
            args = [executable, "-d", "-i", identity]
            if kind == "pipe":
                return run(*args, given=data)
            path = WORK / "input"
            path.write_bytes(data)
            return run(*args, path)
        previous = read(old)
        current = read(PROGRAM)
        check(f"{kind} {name}", current == previous)
        check(f"{kind} {name} prefix", content.startswith(current[1]))
        check(f"{kind} {name} status", current[0] == 0, name == "intact")


compare("intact", file)
for i in range(10):
    offset = start + i * sealed
    for at in [offset, min(offset + piece, len(file) - 1)]:
        compare(f"flip {at}", file[:at] + bytes([file[at] ^ 1]) + file[at + 1:])
    for at in (offset - 1, offset, offset + 1):
        compare(f"cut {at}", file[:at])
compare("two errors", file[:start + sealed] + bytes(sealed * 2) + file[start + sealed * 3:])
compare("trailing", file + b"x")


def waiting(args, prefix, count):
    with subprocess.Popen([PROGRAM, *args], cwd=WORK, env=ENVIRONMENT, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        try:
            child.stdin.write(prefix)
            child.stdin.flush()
            out = bytearray()
            deadline = time.monotonic() + 5
            while len(out) < count:
                left = deadline - time.monotonic()
                if left <= 0 or not select.select([child.stdout], [], [], left)[0]:
                    break
                more = os.read(child.stdout.fileno(), count - len(out))
                if not more:
                    break
                out.extend(more)
            return bytes(out)
        finally:
            child.communicate(timeout=10)


check("encrypt while input pauses", len(waiting(["-r", recipient], content[:piece + 1], start + sealed)), start + sealed)
check("open while input pauses", waiting(["-d", "-i", identity], file[:start + sealed + 1], piece) == content[:piece])
report("ordered")
