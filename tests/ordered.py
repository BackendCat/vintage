"""Check committed prefixes against an old executable and stop a pipe between pieces."""

import os
import random
import select
import socket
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


def read_error(executable, data):
    # After these bytes the next read returns EAGAIN. Keep the sending end open.
    source, writer = socket.socketpair()
    with source, writer:
        source.setblocking(False)
        writer.settimeout(3)
        writer.sendall(data)
        result = subprocess.run([executable, "-d", "-i", identity], cwd=WORK, env=ENVIRONMENT,
                                stdin=source, capture_output=True, timeout=10)
        return result.returncode, result.stdout, result.stderr


prefix = file[:start + 2 * sealed + 1]
for name, data, count in [
    ("input error", prefix, 2),
    ("bad tag before input error", prefix[:start + sealed] + bytes(sealed) + b"x", 1),
]:
    previous = read_error(old, data)
    current = read_error(PROGRAM, data)
    check(name, current == previous)
    check(name + " prefix", current[1] == content[:piece * count])
    check(name + " status", current[0] != 0)

# File output must still roll back after a worker has written good pieces.
target = WORK / "output"
for i in (0, 1, 4, 8):
    at = start + i * sealed
    target.write_bytes(b"keep")
    data = file[:at] + bytes([file[at] ^ 1]) + file[at + 1:]
    status, out, _ = run(PROGRAM, "-d", "-i", identity, "-o", target, given=data)
    check(f"rollback {i}", (status, out, target.read_bytes()), (1, b"", b"keep"))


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
