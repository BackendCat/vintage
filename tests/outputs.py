"""Where the output goes, and what is left when something goes wrong."""

import os
import resource
import signal
import stat
import subprocess
import time
from pathlib import Path

from kit import ENVIRONMENT, PROGRAM, WORK, check, report, run, vintage, wait_until, written
from samples import PIECE, content, expects, file, keys, leaves_nothing, old_file, old_keys, plain, recipient, sealed

expects("out", "link", "folder")
out = written("out", b"old")
out.chmod(0o640)
check("over an old file", vintage("-d", "-i", keys, "-o", out, file)[:2], (0, b""))
check("over an old file: its content and mode", (out.read_bytes(), stat.S_IMODE(out.stat().st_mode)), (content, 0o640))
subprocess.run(["setfacl", "-m", "u:1:r", out], check=True)
rights = run("getfacl", "-c", out)[1]
check("over an old file with an access list", vintage("-d", "-i", keys, "-o", out, file)[:2], (0, b""))
check("over an old file: its access list", (b"user:bin:r--" in rights or b"user:daemon:r--" in rights, run("getfacl", "-c", out)[1]), (True, rights))
subprocess.run(["setfacl", "-b", out], check=True)
other_groups = [group for group in os.getgroups() if group != os.getgid()]
if other_groups:
    os.chown(out, -1, other_groups[0])
    check("over an old file of another group", vintage("-d", "-i", keys, "-o", out, file)[:2], (0, b""))
    check("over an old file: its group", (out.stat().st_gid, stat.S_IMODE(out.stat().st_mode)), (other_groups[0], 0o640))
out.unlink()
for arguments, mode in ((["-d", "-i", keys, "-o", out, file], 0o600), (["-r", recipient, "-o", out, plain], 0o644)):
    check(f"a new file, {arguments[0]}", (vintage(*arguments, preexec_fn=lambda: os.umask(0o022))[0], stat.S_IMODE(out.stat().st_mode)), (0, mode))
    out.unlink()
written("out", b"old").chmod(0o640)
(WORK / "link").symlink_to("out")
out.write_bytes(b"old")
check("through a link", vintage("-d", "-i", keys, "-o", "link", file)[:2], (0, b""))
check("through a link: it stays one", ((WORK / "link").is_symlink(), out.read_bytes()), (True, content))
out.write_bytes(b"old")
# The absolute name fits on Linux, but the temporary name in the same directory would not.
deep = WORK
while len(os.fsencode(deep)) < 4054:
    left = 4054 - len(os.fsencode(deep))
    deep /= "g" * (239 if left == 242 else min(240, left - 1))
    deep.mkdir()
(deep / "x").write_bytes(b"old")
status, _, _ = vintage("-d", "-i", keys, "-o", (deep / "x").relative_to(WORK), file)
check("a short relative name in a deep folder", (status, (deep / "x").read_bytes() == content), (0, True))
(deep / "x").unlink()
while deep != WORK:
    deep.rmdir()
    deep = deep.parent

folder = WORK / "folder"
folder.mkdir()
# This time only the resolved folder name leaves space for a temporary name.
long_name = "folder/../" * 406 + "out"
status, _, _ = vintage("-d", "-i", keys, "-o", long_name, file)
check("a long spelling of a short name", (status, out.read_bytes() == content), (0, True))
out.write_bytes(b"old")
status, _, error = vintage("-d", "-i", keys, "-o", folder, file)
check("the output is a folder", (status, "directory" in error), (1, True))
status, _, error = vintage("-d", "-i", keys, "-o", "nowhere/out", file)
check("the output is in no folder", (status, "nowhere" in error), (1, True))
(folder / "old").write_bytes(b"old")
folder.chmod(0o500)
for name in "new", "old":
    status, _, error = vintage("-d", "-i", keys, "-o", folder / name, file)
    check(f"a folder that can't be written: {name}", (status, "no new file can be made" in error), (1, True))
folder.chmod(0o700)
check("a folder that can't be written: nothing changed", [(path.name, path.read_bytes()) for path in folder.iterdir()], [("old", b"old")])
(folder / "old").chmod(0o400)
status, _, error = vintage("-d", "-i", keys, "-o", folder / "old", file)
check("a file that is protected", (status, (folder / "old").read_bytes()), (1, b"old"))
status, _, error = vintage("-r", recipient, "-o", "/dev/null", plain)
check("the output is a device", (status, stat.S_ISCHR(os.stat("/dev/null").st_mode)), (0, True))
status, _, error = vintage("-d", "-i", keys, "-o", "/dev/full", file)
check("a device that is full", (status, "Throw it away" in error), (3, True))
status, _, error = run("sh", "-c", f'"$VINTAGE" -r {recipient} plain > /dev/full')
check("the standard output is full", (status, "Throw it away" in error), (3, True))

os.mkfifo(WORK / "pipe")
with open(WORK / "received", "wb") as received:
    reader = subprocess.Popen(["cat", WORK / "pipe"], stdout=received)
    status, _, _ = vintage("-d", "-i", keys, "-o", "pipe", file)
    reader.wait(60)
check("the output is a pipe with a name", (status, (WORK / "received").read_bytes()), (0, content))
(WORK / "pipe").unlink()
(WORK / "received").unlink()
status, _, error = run("sh", "-c", f'{{ "$VINTAGE" -d -i keys.txt file.age; echo "ends with $?" >&2; }} | head -c 10 > /dev/null')
check("the reader goes away", ("ends with 3" in error or "ends with 0" in error), True)

damaged = sealed[:-1] + bytes([sealed[-1] ^ 1])
status, output, error = vintage("-d", "-i", keys, given=damaged)
check("damaged at the end, to a pipe", (status, output, "Throw it away" in error), (3, content[:3 * PIECE], True))
check("damaged at the end, to a file", vintage("-d", "-i", keys, "-o", out, given=damaged)[:2], (1, b""))
check("damaged at the end, to a file: the old one stays", out.read_bytes(), b"old")


def no_more_than(size):
    return lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))


for arguments in (["-d", "-i", keys, "-o", out, file], ["-r", recipient, "-o", out, plain]):
    status, _, error = vintage(*arguments, preexec_fn=no_more_than(PIECE))
    check(f"no space, {arguments[0]}", (status, "File too large" in error, out.read_bytes()), (1, True, b"old"))
leaves_nothing("outputs")
for path in "/dev/stdout", "/dev/fd/1", "/proc/self/fd/1":
    check(f"{path}, which is a pipe", vintage("-d", "-i", keys, "-o", path, file)[:2], (0, content))

for arguments in ["keygen"], ["keygen", "-y", keys]:
    with open("/dev/full", "wb") as full:
        done = subprocess.run([PROGRAM, *arguments], stdout=full, stderr=subprocess.PIPE, env=ENVIRONMENT, cwd=WORK, timeout=60)
    check(f"{arguments[:2]}: the standard output is full", (done.returncode, b"Throw it away" in done.stderr), (3, True))
folder.chmod(0o300)
status, _, error = vintage("-d", "-i", keys, "-o", folder / "new", file)
folder.chmod(0o700)
check("a folder that can't be read, so not synced", (status, "may not survive a power cut" in error, (folder / "new").read_bytes()), (4, True, content))
(folder / "new").unlink()

# ---- A file that is read is never written

key_bytes = keys.read_bytes()
(WORK / "hard").hardlink_to(keys)
(WORK / "soft").symlink_to("keys.txt")
expects("hard", "soft")
for name in "keys.txt", "hard", "soft":
    for command in (f"-d -i - -o {name} file.age < keys.txt", f"-e -i - -o {name} plain < keys.txt", f"-R - -o {name} plain < keys.txt",
                    f"-d -i {name} -o keys.txt file.age", f"keygen -y -o {name} < keys.txt", f"-d -i {name} file.age 1<> keys.txt",
                    f"-e -i {name} plain >> keys.txt", f"keygen -y {name} 1<> keys.txt", f"-r {recipient} -o {name} < keys.txt"):
        status, _, error = run("sh", "-c", f'"$VINTAGE" {command}')
        check(f"the keys are not lost by {command}: {error.strip()}", (status, keys.read_bytes()), (2, key_bytes))
for command in f"-r {recipient} plain >> plain", f"-r {recipient} -o plain < plain", f"-r {recipient} < plain 1<> plain":
    check(f"the input is not lost by {command}", run("sh", "-c", f'"$VINTAGE" {command}')[0], 2)
leaves_nothing("files that are read")

# ---- A closed descriptor

for number in 0, 1, 2:
    for arguments in (["-d", "-i", old_keys, "-o", "new", old_file], ["-r", recipient, "-o", "new", plain], ["keygen", "-o", "new"]):
        status, output, _ = vintage(*arguments, preexec_fn=lambda: os.close(number))
        check(f"descriptor {number} is closed, {arguments[0]}", (status, output), (2, b""))
        leaves_nothing(f"descriptor {number} is closed, {arguments[0]}")

# ---- Others may read a new key

expects("key")
for mode, warns in (0o644, True), (0o640, True), (0o600, False):
    written("key", b"").chmod(mode)
    status, _, error = run("sh", "-c", '"$VINTAGE" keygen > key')
    check(f"a key into a file of mode {mode:o}", (status, "warning: others on this computer" in error), (0, warns))

# ---- Interrupted


def begin(process):
    """Comes back when the program has begun its new file and waits for more. The file has no name where the file system can do that, and the program
    keeps its open files from us. But the system says which signals it waits for, and it does so from just before it makes the file."""
    process.stdin.write(sealed[:2 * PIECE])
    process.stdin.flush()
    wait_until(process, lambda: waits_for(process, signal.SIGTERM))
    time.sleep(0.05)


def waits_for(process, number):
    lines = dict(line.split(":\t", 1) for line in Path(f"/proc/{process.pid}/status").read_text().splitlines())
    return any(int(lines[what], 16) >> (number - 1) & 1 for what in ("SigBlk", "SigCgt"))


for number in signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT, signal.SIGUSR1, signal.SIGUSR2:
    for output in "out", "new":
        process = subprocess.Popen([PROGRAM, "-d", "-i", keys, "-o", output], stdin=subprocess.PIPE, stderr=subprocess.PIPE, env=ENVIRONMENT, cwd=WORK)
        begin(process)
        # The system takes a process from its user if it may leave no core file. Then no other program of theirs can read it.
        owners = [os.stat(f"/proc/{number_of}/mem").st_uid for number_of in (os.getpid(), process.pid)]
        check("a core file and other programs don't get the memory", owners, [os.getuid(), 0])
        process.send_signal(number)
        error = process.communicate()[1].decode()
        check(f"signal {number}, {output}", (process.returncode, "interrupted" in error, out.read_bytes()), (1, True, b"old"))
        leaves_nothing(f"signal {number}, {output}")

process = subprocess.Popen([PROGRAM, "-d", "-i", keys, "-o", "new"], stdin=subprocess.PIPE, stderr=subprocess.PIPE, env=ENVIRONMENT, cwd=WORK,
                           preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_IGN))
begin(process)
process.send_signal(signal.SIGHUP)
time.sleep(0.2)
error = process.communicate(sealed[2 * PIECE:])[1]
check("a signal that is ignored, as by nohup", (process.returncode, error, (WORK / "new").read_bytes()), (0, b"", content))
(WORK / "new").unlink()

process = subprocess.Popen([PROGRAM, "-d", "-i", keys, "-o", "new"], stdin=subprocess.PIPE, stderr=subprocess.PIPE, env=ENVIRONMENT, cwd=WORK)
begin(process)
written("new", b"by somebody else")
error = process.communicate(sealed[2 * PIECE:])[1]
check("a file that appears meanwhile", (process.returncode, b"is not replaced" in error, (WORK / "new").read_bytes()), (1, True, b"by somebody else"))
expects("new")
leaves_nothing("a file that appears meanwhile")
report("outputs")
