"""What is there if the program is stopped, or the system fails, at any single step of writing a file. `strace` does both. Each file is written in both
ways: without a name until it is whole, and as on a file system that has no such files, under a hidden name."""

import itertools
import os
import shutil
import stat
import sys

from kit import PROGRAM, WORK, check, report, run, vintage, written
from samples import content, expects, file, keys, leaves_nothing, plain, recipient

STRACE = shutil.which("strace")
if STRACE is None:
    sys.exit("steps.py needs strace")
# All that the program does to files. `unlinkat` and `unlink` come only after a failure.
CALLS = "openat", "write", "fchown", "fchmod", "fsetxattr", "fremovexattr", "fsync", "linkat", "rename", "renameat", "renameat2"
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


def refusal_of_unnamed(arguments):
    """What lets `strace` say that the file system has no files without a name."""
    output.unlink(missing_ok=True)
    traced(arguments, "--trace=openat")
    opened = trace.read_text().splitlines()
    [at] = [at for at, line in enumerate(opened) if "O_TMPFILE" in line]
    return [f"--inject=openat:error=EOPNOTSUPP:when={at + 1}"]


def has_unnamed():
    try:
        os.close(os.open(folder, os.O_WRONLY | os.O_TMPFILE, 0o600))
    except OSError as error:
        print(f"files without a name are not tested here: {error}")
        return False
    return True


# A transient error on either name must not allow replacement of the input.
source = folder / "source"
alias = folder / "alias"
alias.symlink_to(source.name)
for number, fault in ((1, "EIO"), (2, "EIO"), (2, "ENOENT"), ("2..3", "ENOENT")):
    source.write_bytes(OLD)
    status, _, _ = traced(["-r", recipient, "-o", alias, source], "--trace=statx", f"--inject=statx:error={fault}:when={number}")
    check(f"can't identify file number {number}, {fault}", (fault in trace.read_text(), status, source.read_bytes() == OLD, alias.is_symlink()),
          (True, 1, True, True))
alias.unlink()
source.unlink()

# Check the name before creating a file, including just before a plain rename.
create = ["-r", recipient, "-o", output, plain]
fallback = ["--inject=openat:error=EOPNOTSUPP:when=4", "--inject=renameat2:error=EINVAL:when=1"]
for arguments, number, way in ((["keygen", "-o", output], 1, []), (create, 5, []), (create, 7, fallback)):
    output.unlink(missing_ok=True)
    status, _, _ = traced(arguments, "--trace=statx,openat,renameat2", f"--inject=statx:error=EIO:when={number}", *way)
    check(f"can't check a new name at lookup {number}", ("EIO" in trace.read_text(), status, list(folder.iterdir())), (True, 1, []))

# If an old file appears to vanish on open, treating it as new can lose its permissions.
output.write_bytes(OLD)
output.chmod(0o600)
status, _, _ = traced(create, "--trace=statx,openat,renameat2", "--inject=openat:error=ENOENT:when=2..4+2",
                      "--inject=statx:error=ENOENT:when=4..6+2", "--inject=renameat2:error=EINVAL:when=1")
check("an existing file appears to vanish", (status, output.read_bytes() == OLD, stat.S_IMODE(output.stat().st_mode)), (1, True, 0o600))


for (work, (arguments, has_old, is_whole, is_private)), is_unnamed in itertools.product(works.items(), (True, False) if has_unnamed() else (False,)):
    name = f"{work}, {'without a name' if is_unnamed else 'under a hidden name'}"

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

    way = [] if is_unnamed else refusal_of_unnamed(arguments)
    begin()
    status, _, _ = traced(arguments, f"--trace={','.join(CALLS)}", *way)
    check(f"{name}: undisturbed", (status, is_new_and_whole()), (0, True))
    done = [line.split("(")[0] for line in trace.read_text().splitlines()]
    steps = [(call, done[:at + 1].count(call)) for at, call in enumerate(done)]
    order = [call[:6] for call in done if call in ("fsync", "linkat") or call.startswith("rename")]
    names = ["linkat", "rename"][not is_unnamed:1 + (has_old or not is_unnamed)]
    check(f"{name}: the file is synced, named, and then both are synced", order, ["fsync", *names, "fsync", "fsync"])

    for call, count in steps:
        if call == "openat" and way:
            # `strace` can disturb a call in one way only.
            continue
        where = f"{name}, {call} number {count}"
        begin()
        status, _, _ = traced(arguments, f"--trace={call},openat", f"--inject={call}:signal=KILL:when={count}", *way)
        check(f"{where}: stopped", status, -9)
        beside = [path.read_bytes() for path in folder.iterdir() if path != output]
        if is_unnamed:
            # A file that replaces another one has a hidden name for that one step.
            is_between = has_old and call.startswith("rename")
            check(f"{where}: stopped, and nothing is left over, or a whole file", (len(beside), all(map(is_whole, beside))), (int(is_between), True))
        check(f"{where}: stopped, and the output is whole or as before", is_unchanged() or is_new_and_whole())
        if is_private:
            check(f"{where}: stopped, and nobody else may read", [path.name for path in folder.iterdir() if stat.S_IMODE(path.stat().st_mode) != 0o600], [])

        begin()
        status, _, error = traced(arguments, f"--trace={call},openat", f"--inject={call}:error=EIO:when={count}", *way)
        is_there = status in (0, 4)
        check(f"{where}: failed with {status}: {error.strip()[-200:]}", is_new_and_whole() if is_there else is_unchanged())
        check(f"{where}: failed, and the status is 0, 1 or 4", status in (0, 1, 4))
        if call == "fsync":
            check(f"{where}: status and warning at this sync", (status, "may not survive a power cut" in error),
                  (1, False) if count == 1 else (4, True))
        check(f"{where}: failed, and nothing is left over", [path.name for path in folder.iterdir() if path != output], [])

    if has_old and not is_unnamed:
        begin()
        status, _, error = traced(arguments, "--trace=openat,fchmod,unlink,unlinkat", "--inject=fchmod:error=EPERM:when=1",
                                  "--inject=unlink,unlinkat:error=EIO:when=1", *way)
        left = [path for path in folder.iterdir() if path != output]
        check(f"{name}: failed to set rights and to remove the file", (status, is_unchanged(), len(left),
              all(path.name in error and path.stat().st_size == 0 for path in left)), (1, True, 1, True))

    begin()
    last_sync = done.count("fsync")
    status, _, error = traced(arguments, "--trace=fsync,openat", f"--inject=fsync:error=EIO:when={last_sync}", *way)
    check(f"{name}: the folder can't be synced", (status, "may not survive a power cut" in error, is_new_and_whole()), (4, True, True))
    if not has_old and not is_unnamed:
        begin()
        status, _, error = traced(arguments, "--trace=renameat2,openat", "--inject=renameat2:error=EINVAL:when=1", *way)
        if arguments[0] == "keygen":
            found = status, "take another folder for keys" in error, is_unchanged()
        else:
            found = status == 0, is_new_and_whole(), True
        check(f"{name}: the file system can't name a file without replacing: {error.strip()}", found, (1 if arguments[0] == "keygen" else True, True, True))
        check(f"{name}: and nothing is left over", [path.name for path in folder.iterdir() if path != output], [])
leaves_nothing("steps")
report("steps")
