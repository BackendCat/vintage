"""What several threads could spoil: the order of the pieces, what comes out before an error, what is left behind, and the
work on a machine that gives fewer threads or little memory. Nothing of this is proved. `strace` refuses the threads."""

import os
import random
import resource
import shutil
import signal
import subprocess
import sys
import threading
import time

from kit import ENVIRONMENT, PROGRAM, WORK, check, new_key, report, run, vintage, written

STRACE = shutil.which("strace")
if STRACE is None:
    sys.exit("workers.py needs strace")
SEED = int(os.environ.get("VINTAGE_SEED", random.SystemRandom().getrandbits(32)))
print(f"VINTAGE_SEED={SEED}")
chance = random.Random(SEED)
PIECE = 65536
SEALED = PIECE + 16
COUNT = 40
keys, recipient = new_key("keys.txt", "-pq=false")
content = chance.randbytes((COUNT - 1) * PIECE + 1234)
plain = written("plain", content)
sealed = vintage("-r", recipient, plain)[1]
file = written("file.age", sealed)
start = len(sealed) - len(content) - COUNT * 16
encrypting = ["-r", recipient]
decrypting = ["-d", "-i", keys]
out = WORK / "out"
trace = WORK / "trace"


def opened(data):
    return vintage(*decrypting, given=data)[:2]


def reason(data):
    return vintage(*decrypting, given=data)[2].splitlines()[0]


def leaves_the_old(what, found, status=1):
    hidden = [path.name for path in WORK.iterdir() if path.name.startswith(".vintage-")]
    check(what, (found, out.read_bytes(), hidden), (status, b"old", []))


check("forty pieces, encrypted and decrypted", opened(sealed), (0, content))

# ---- What comes out before an error is the content up to the first bad piece, whatever became of the pieces behind it

for bad in 0, 1, 2, 3, 4, 7, COUNT - 2, COUNT - 1:
    at = start + bad * SEALED + chance.randrange(1000)
    damaged = sealed[:at] + bytes([sealed[at] ^ 1]) + sealed[at + 1:]
    status = 3 if bad else 1
    check(f"piece {bad} is damaged, to a pipe", opened(damaged), (status, content[:bad * PIECE]))
    out.write_bytes(b"old")
    leaves_the_old(f"piece {bad} is damaged, to a file", vintage(*decrypting, "-o", out, given=damaged)[0])
for one in 1, 5, 17:
    first, second = (start + piece * SEALED for piece in (one, one + 1))
    swapped = sealed[:first] + sealed[second:second + SEALED] + sealed[first:second] + sealed[second + SEALED:]
    check(f"pieces {one} and {one + 1} are swapped", opened(swapped), (3, content[:one * PIECE]))
    check(f"piece {one} is missing", opened(sealed[:first] + sealed[second:]), (3, content[:one * PIECE]))
    check(f"cut behind piece {one}", opened(sealed[:second]), (3, content[:one * PIECE]))
check("two files in a row", opened(sealed + sealed), (3, content[:(COUNT - 1) * PIECE]))
short = vintage(*encrypting, given=b"short")[1]
status, output, error = vintage(*decrypting, given=short + b"x")
check("a byte after a short last piece", (status, output, "added behind the end" in error), (1, b"", True))
third = start + 3 * SEALED
three = vintage(*encrypting, given=content[:3 * PIECE])[1]
for text, data in {"was damaged": sealed[:third] + bytes(SEALED) + sealed[third + SEALED:], "the file was cut": sealed[:third], "behind the end": three + b"x"}.items():
    check(f"the message says: {text}", text in reason(data))
status, output, error = run("sh", "-c", f'cat plain plain | "$VINTAGE" -r {recipient} | "$VINTAGE" -d -i keys.txt')
check("two contents in a row", (status, output == content * 2), (0, True))



# The first wait for input also watches for signals while the output is hidden.
out.write_bytes(b"old")
status, output, error = run(STRACE, "-qq", "-o", trace, "--trace=poll", "--inject=poll:error=ENOMEM:when=1",
                            PROGRAM, *encrypting, "-o", out, plain)
leaves_the_old("a failed wait for input", status)
check("report the failed wait", (output, "can't wait for input" in error), (b"", True))

# The file is read last, in parts of 65536 bytes and once more for its end.
run(STRACE, "-f", "-qq", "-o", trace, "--trace=read", PROGRAM, *decrypting, file)
earlier = trace.read_text().count("read(") - (-(-len(sealed) // 65536) + 1)


def before_a_read_error(path):
    """The eighth read of the file fails, as with a broken disk, while pieces of the others are still at work."""
    return run(STRACE, "-f", "-qq", "-o", trace, "--trace=read", f"--inject=read:error=EIO:when={earlier + 8}", PROGRAM, *decrypting, path)


status, output, error = before_a_read_error(file)
check("a read error: what was read before still comes out", (status, output == content[:(7 * PIECE - start - 1) // SEALED * PIECE]), (3, True))
check("a read error: the message says so", str(file) in error)
damaged = written("damaged", sealed[:start + 5 * SEALED] + bytes(SEALED) + sealed[start + 6 * SEALED:])
status, output, error = before_a_read_error(damaged)
check("a damaged piece before a read error is the one that is told", (status, output, "was damaged" in error), (3, content[:5 * PIECE], True))

# ---- Fewer threads


def with_threads(count, arguments, *options):
    """Linux refuses every thread behind the first `count`."""
    return run(STRACE, "-f", "-qq", "-o", trace, "--trace=clone,clone3", f"--inject=clone,clone3:error=EAGAIN:when={count + 1}+", PROGRAM, *arguments)


def on_processors(count):
    chosen = sorted(os.sched_getaffinity(0))[:count]
    return lambda: os.sched_setaffinity(0, chosen)


available = len(os.sched_getaffinity(0))
for count in 0, 1, 2:
    if available > count:
        check(f"with {count} threads, encrypted", opened(with_threads(count, [*encrypting, plain])[1]), (0, content))
        check(f"with {count} threads, decrypted", with_threads(count, [*decrypting, file])[:2], (0, content))
        if available > 1:
            check(f"with {count} threads: Linux refused the next", "EAGAIN" in trace.read_text())
        at = start + 6 * SEALED
        written("damaged", sealed[:at] + bytes(SEALED) + sealed[at + SEALED:])
        check(f"with {count} threads, damaged", with_threads(count, [*decrypting, "damaged"])[:2], (3, content[:6 * PIECE]))


def threads_of(options):
    """How many there are while it waits for more, with several pieces behind it."""
    some = start + 6 * SEALED + 1
    with subprocess.Popen([PROGRAM, *decrypting], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=ENVIRONMENT, cwd=WORK, **options) as process:
        # A pipe holds one piece, so somebody has to read while this writes.
        writer = threading.Thread(target=lambda: (process.stdin.write(sealed[:some]), process.stdin.flush()))
        writer.start()
        # If a piece never comes, this ends the program, and the check below fails.
        patience = threading.Timer(20, process.kill)
        patience.start()
        came = process.stdout.read(6 * PIECE)
        patience.cancel()
        writer.join()
        count = len(os.listdir(f"/proc/{process.pid}/task")) if process.poll() is None else 0
        try:
            came += process.communicate(sealed[some:], timeout=30)[0]
        except BrokenPipeError:
            pass
    check("the pieces come while the input waits, and the rest behind them", (process.returncode, came == content), (0, True))
    return count


check("one processor, so one thread", threads_of({"preexec_fn": on_processors(1)}), 1)
check("two processors", threads_of({"preexec_fn": on_processors(2)}), min(available, 2) + 1 if available > 1 else 1)
check("never more than four threads", threads_of({}), min(available, 3) + 1 if available > 1 else 1)

# ---- Little memory: it is right or it fails, and an old file stays

# The program itself takes 256 MiB of addresses, and each thread 8 MiB and what it allocates.
for mebibytes in range(264, 344, 8):
    out.write_bytes(b"old")
    limit = mebibytes << 20
    status, _, _ = vintage(*decrypting, "-o", out, file, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS, (limit, limit)))
    found = out.read_bytes()
    check(f"{mebibytes} MiB of addresses: status {status}", found == (content if status == 0 else b"old"))
    for path in WORK.glob(".vintage-*"):
        path.unlink()

# ---- An output that fails in the middle

for arguments, given in (decrypting, sealed), (encrypting, content):
    name = "decrypting" if given is sealed else "encrypting"
    for taken in 1, 5 * PIECE, 20 * PIECE:
        with subprocess.Popen([PROGRAM, *arguments, file if given is sealed else plain], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              env=ENVIRONMENT, cwd=WORK) as process:
            came = process.stdout.read(taken)
            process.stdout.close()
            error = process.stderr.read()
            check(f"{name}: the reader goes away behind {taken} bytes", (process.wait(30), b"Throw it away" in error), (3, True))
            if given is sealed:
                check(f"{name}: what it got behind {taken} bytes", came == content[:taken])
    for size in PIECE, 11 * PIECE + 5:
        out.write_bytes(b"old")
        limit = lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))
        leaves_the_old(f"{name}: no space behind {size} bytes", vintage(*arguments, "-o", out, given=given, preexec_fn=limit)[0])

# ---- A signal while the workers are busy

for number in signal.SIGINT, signal.SIGTERM:
    for arguments, given in (decrypting, sealed), (encrypting, content):
        for _ in range(12):
            out.write_bytes(b"old")
            # The input stays open, so without the signal the program would wait for more.
            with subprocess.Popen([PROGRAM, *arguments, "-o", out], stdin=subprocess.PIPE, stderr=subprocess.PIPE, env=ENVIRONMENT, cwd=WORK) as process:
                process.stdin.write(given[:start + chance.randrange(4, 30) * SEALED])
                process.stdin.flush()
                time.sleep(chance.random() / 500)
                process.send_signal(number)
                error = process.communicate(timeout=30)[1]
                leaves_the_old(f"signal {number}, {arguments[0]}", process.returncode)
                check(f"signal {number}, {arguments[0]}: it says so", b"interrupted" in error)

report("workers")
