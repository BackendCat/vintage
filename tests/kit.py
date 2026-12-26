"""What the tests share: the programs, a folder of their own, a terminal for passphrases, and the counts."""

import atexit
import os
import pty
import select
import shutil
import subprocess
import sys
import tempfile
import termios
from pathlib import Path

ROOT = Path(__file__).parent.parent
TOOLS = Path(os.environ.get("VINTAGE_TOOLS", ROOT / ".cache/tools"))
PROGRAM = Path(os.environ.get("VINTAGE", ROOT / ".scratch/unproved/vintage_cli")).absolute()
DRIVER = Path(os.environ.get("VINTAGE_DRIVER", ROOT / ".scratch/unproved/driver"))
SCRIPT = ROOT / "programs/vintage_cli/vintage.sh"
AGE, AGE_KEYGEN = TOOLS / "age/age", TOOLS / "age/age-keygen"
RAGE = TOOLS / "rage/rage"
VECTORS = TOOLS / "CCTV/age/testdata"
WORK = Path(tempfile.mkdtemp(prefix="vintage-", dir=os.environ.get("VINTAGE_WORK")))
atexit.register(shutil.rmtree, WORK)
ENVIRONMENT = {"PATH": os.environ["PATH"], "HOME": str(WORK), "LANG": "C.UTF-8", "VINTAGE": str(PROGRAM),
               "AGE_PQC_WARNINGS": "SILENCE_I_KNOW_ITS_NOT_SAFE"}

executed = 0
failures = []


def check(name, found, expected=True):
    global executed
    executed += 1
    if found != expected:
        failures.append(name)
        print(f"FAILED {name}\n  found    {str(found)[:600]}\n  expected {str(expected)[:600]}")


def report(what):
    print(f"{what}: {executed} checks, {len(failures)} failed")
    sys.exit(bool(failures))


def run(*arguments, given=b"", **options):
    """The status and both outputs, of a process that has no terminal."""
    done = subprocess.run([str(argument) for argument in arguments], input=given, capture_output=True, env=ENVIRONMENT, cwd=WORK,
                          start_new_session=True, timeout=600, **options)
    return done.returncode, done.stdout, done.stderr.decode(errors="replace")


def vintage(*arguments, given=b"", **options):
    return run(PROGRAM, *arguments, given=given, **options)


def at_terminal(*arguments, typed=(), given=b"", hides=True):
    """The same at a terminal, where each line is typed once it is asked for. The last value is what the terminal showed."""
    ours, theirs = pty.openpty()
    if hides:
        settings = termios.tcgetattr(theirs)
        settings[3] &= ~termios.ECHO
        termios.tcsetattr(theirs, termios.TCSANOW, settings)
    path = os.ttyname(theirs)

    def take_terminal():
        os.setsid()
        os.close(os.open(path, os.O_RDWR))

    process = subprocess.Popen([str(argument) for argument in arguments], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, env=ENVIRONMENT, cwd=WORK, preexec_fn=take_terminal)
    shown = b""
    for line in typed:
        while not shown.endswith(b": "):
            if select.select([ours], [], [], 0.05)[0]:
                shown += os.read(ours, 1000)
            elif process.poll() is not None:
                break
        if process.poll() is not None:
            break
        os.write(ours, line + b"\n")
        shown += b"|"
    output, error = process.communicate(given, timeout=600)
    # While it is open, the terminal has no end. So it stays open until nobody else writes to it.
    os.close(theirs)
    try:
        while more := os.read(ours, 1000):
            shown += more
    except OSError:
        pass
    os.close(ours)
    return process.returncode, output, error.decode(errors="replace"), shown


def written(name, content):
    path = WORK / name
    path.write_bytes(content)
    return path


def new_key(name, *options):
    path = WORK / name
    status, _, error = vintage("keygen", *options, "-o", path)
    assert status == 0, error
    return path, error.strip().removeprefix("Public key: ")
