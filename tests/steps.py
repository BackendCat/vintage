"""What is there if the program is stopped, or the system fails, at any single step of writing a file. `strace` does both."""

import shutil
import stat
import sys

from kit import PROGRAM, WORK, check, report, run, vintage, written
from samples import content, expects, file, keys, leaves_nothing, plain, recipient

STRACE = shutil.which("strace")
if STRACE is None:
    sys.exit("steps.py needs strace")
# All that the program does to files. `unlinkat` and `unlink` come only after a failure.
CALLS = "openat", "write", "fchown", "fchmod", "fsetxattr", "fremovexattr", "fsync", "rename", "renameat", "renameat2"
OLD = b"what was there before\n"
folder = WORK / "folder"
folder.mkdir()
expects("folder", "trace")
trace = written("trace", b"")
output = folder / "output"


def is_key_file(text):
    lines = text.split(b"\n")
    return len(lines) == 4 and lines[2].startswith(b"AGE-SECRET-KEY-PQ-1") and vintage("keygen", "-y", given=text)[:2] == (0, lines[1][14:] + b"\n")


def encrypts_plain(text):
    return vintage("-d", "-i", keys, given=text)[:2] == (0, content)


public = vintage("keygen", "-y", keys)[1]
# The call, whether an old file is replaced, whether the output is whole, and whether it is for its owner alone from the first step on.
works = {
    "a new key": (["keygen", "-o", output], False, is_key_file, True),
    "public keys": (["keygen", "-y", "-o", output, keys], False, public.__eq__, True),
    "decrypting to a new file": (["-d", "-i", keys, "-o", output, file], False, content.__eq__, True),
    "decrypting over an old file": (["-d", "-i", keys, "-o", output, file], True, content.__eq__, False),
    "encrypting to a new file": (["-r", recipient, "-o", output, plain], False, encrypts_plain, False),
    "encrypting over an old file": (["-r", recipient, "-o", output, plain], True, encrypts_plain, False),
}


def traced(arguments, *options):
    return run(STRACE, "-qq", "-o", trace, *options, PROGRAM, *arguments)


for name, (arguments, has_old, is_whole, is_private) in works.items():

    def begin():
        for path in folder.iterdir():
            path.unlink()
        if has_old:
            output.write_bytes(OLD)
            output.chmod(0o640)

    def is_unchanged():
        return output.read_bytes() == OLD if has_old else not output.exists()

    def is_new_and_whole():
        return output.exists() and is_whole(output.read_bytes())

    begin()
    status, _, _ = traced(arguments, f"--trace={','.join(CALLS)}")
    check(f"{name}: undisturbed", (status, is_new_and_whole()), (0, True))
    done = [line.split("(")[0] for line in trace.read_text().splitlines()]
    steps = [(call, done[:at + 1].count(call)) for at, call in enumerate(done)]
    order = [call[:6] for call in done if call == "fsync" or call.startswith("rename")]
    check(f"{name}: the file is synced, named, and its folder synced", order, ["fsync", "rename", "fsync"])

    for call, count in steps:
        where = f"{name}, {call} number {count}"
        begin()
        status, _, _ = traced(arguments, f"--trace={call}", f"--inject={call}:signal=KILL:when={count}")
        check(f"{where}: stopped", status, -9)
        check(f"{where}: stopped, and the output is whole or as before", is_unchanged() or is_new_and_whole())
        if is_private:
            check(f"{where}: stopped, and nobody else may read", [path.name for path in folder.iterdir() if stat.S_IMODE(path.stat().st_mode) != 0o600], [])

        begin()
        status, _, error = traced(arguments, f"--trace={call}", f"--inject={call}:error=EIO:when={count}")
        is_there = status == 0 or "is there and whole" in error
        check(f"{where}: failed with {status}: {error.strip()[-200:]}", is_new_and_whole() if is_there else is_unchanged())
        check(f"{where}: failed, and the status is 0 or 1", status in (0, 1))
        check(f"{where}: failed, and nothing is left over", [path.name for path in folder.iterdir() if path != output], [])

    begin()
    last_sync = done.count("fsync")
    status, _, error = traced(arguments, "--trace=fsync", f"--inject=fsync:error=EIO:when={last_sync}")
    check(f"{name}: the folder can't be synced", (status, "may not survive a power cut" in error, is_new_and_whole()), (1, True, True))
    if not has_old:
        begin()
        status, _, error = traced(arguments, "--trace=renameat2", "--inject=renameat2:error=EINVAL:when=1")
        if arguments[0] == "keygen":
            found = status, "take another folder for keys" in error, is_unchanged()
        else:
            found = status == 0, is_new_and_whole(), True
        check(f"{name}: the file system can't name a file without replacing: {error.strip()}", found, (1 if arguments[0] == "keygen" else True, True, True))
        check(f"{name}: and nothing is left over", [path.name for path in folder.iterdir() if path != output], [])
leaves_nothing("steps")
report("steps")
