"""The script for backups that README.md shows: what is left when its producer fails, when two of it run, and when it is cut behind any step."""

import re
import resource
import shutil
import signal
import stat
import subprocess

from kit import ENVIRONMENT, PROGRAM, ROOT, WORK, check, new_key, report, vintage, wait_until, written

[text] = re.findall(r"```bash\n(#!/bin/bash\n.*?)```", (ROOT / "README.md").read_text(), re.DOTALL)
script = written("script", text.encode())
script.chmod(0o755)
pending, backup = WORK / ".pending", WORK / "backup.age"
key, recipient = new_key("key.txt")
other_key, other_recipient = new_key("other.txt")

# Each command of the script, and one that cuts it: once the command is done, the script is killed.
programs = WORK / "programs"
programs.mkdir()
ENVIRONMENT["PATH"] = f"{programs}:{ENVIRONMENT['PATH']}"
producer = written("producer", b'#!/bin/bash\nprintf %s "$CONTENT"\n[ -z "$WAITS" ] || { touch wrote; while [ ! -e release ]; do sleep 0.01; done; }\nexit $FAILS\n')
producer.chmod(0o755)
commands = {"make-backup": producer, "vintage": PROGRAM} | {name: shutil.which(name) for name in ("mkdir", "cmp", "rm", "mv", "rmdir")}
for name, real in commands.items():
    command = programs / name
    command.write_text(f'#!/bin/bash\n"{real}" "$@"\nstatus=$?\n[ "$CUT" != "{name} $1" ] || kill -9 $PPID\nexit $status\n')
    command.chmod(0o755)


def start(content, fails=0, waits="", cut="", **options):
    environment = ENVIRONMENT | {"CONTENT": content, "FAILS": str(fails), "WAITS": waits, "CUT": cut}
    return subprocess.Popen([script], env=environment, cwd=WORK, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, **options)


def end(process):
    process.communicate(timeout=60)
    return process.returncode


def restored():
    status, content, error = vintage("-d", "-i", key, backup)
    check(f"read the backup to the end: {error.strip()}", status, 0)
    return content.decode()


def begin():
    """The backup of the night before, and nothing pending."""
    if pending.exists():
        shutil.rmtree(pending)
    shutil.copyfile(key, WORK / "copy-of-key.txt")
    written("backup.pub", f"{recipient}\n".encode())
    backup.write_bytes(before)


before = vintage("-r", recipient, given=b"old")[1]
begin()
for night in "first", "second":
    check(f"{night} night", (end(start(night)), restored(), pending.exists()), (0, night, False))

begin()
check("the producer fails", (end(start("half", fails=7)), backup.read_bytes()), (7, before))
check("the producer fails: nobody else reads what is left", [stat.S_IMODE(path.stat().st_mode) for path in (pending, pending / "new")], [0o700, 0o600])
check("the producer fails: the next run stops", (end(start("new")), backup.read_bytes(), (pending / "new").read_bytes()), (1, before, b"half"))
shutil.rmtree(pending)
check("the producer fails: the next run after a look", (end(start("new")), restored()), (0, "new"))

begin()
slow = start("complete", waits="yes")
try:
    wait_until(slow, (WORK / "wrote").exists)
except BaseException:
    (WORK / "release").touch()
    raise
check("two runs: the second one stops", (end(start("half", fails=7)), backup.read_bytes()), (1, before))
(WORK / "release").touch()
check("two runs: the first one ends well", (end(slow), restored(), pending.exists()), (0, "complete", False))

for name, content in ("copy-of-key.txt", other_key.read_bytes()), ("backup.pub", f"{other_recipient}\n".encode()):
    for new in "new", "":
        begin()
        written(name, content)
        check(f"another key in {name}, and a backup of {len(new)} bytes", (end(start(new)) != 0, backup.read_bytes(), pending.exists()), (True, before, True))

begin()
too_small = start("x" * 1000, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (1024, 1024)))
check("no space for the encrypted file", (end(too_small), backup.read_bytes()), (1, before))

begin()
backup.unlink()
backup.mkdir()
check("the backup's name is a folder", (end(start("new")) != 0, list(backup.iterdir()), (pending / "new.age").exists()), (True, [], True))
backup.rmdir()

steps = "mkdir .pending", "make-backup ", "vintage -R", "vintage -d", "cmp -", "rm .pending/new", "mv -T", "rmdir .pending"
for at, step in enumerate(steps):
    begin()
    check(f"cut behind {step}", end(start("new", cut=step)), -signal.SIGKILL)
    check(f"cut behind {step}: the backup", restored(), "new" if at >= steps.index("mv -T") else "old")
    now = backup.read_bytes()
    if step != "rmdir .pending":
        left = sorted((path.name, path.read_bytes()) for path in pending.iterdir())
        check(f"cut behind {step}: the next run changes nothing", (end(start("next")), backup.read_bytes()), (1, now))
        check(f"cut behind {step}: and keeps what is pending", sorted((path.name, path.read_bytes()) for path in pending.iterdir()), left)
        shutil.rmtree(pending)
    check(f"cut behind {step}: the run after a look", (end(start("next")), restored()), (0, "next"))
report("backup")
