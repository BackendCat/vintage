"""What the tests share: the programs, a folder of their own, a terminal for passphrases, and the counts."""

import atexit
import fcntl
import os
import pty
import resource
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import termios
import time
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

TIMEOUT = 60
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


# A shell lets what it starts in the background ignore these, and the programs under test would inherit that.
for number in signal.SIGINT, signal.SIGQUIT:
    signal.signal(number, signal.SIG_DFL)

# A program that reads what it writes would fill the disk. Each process of the tests inherits this limit.
resource.setrlimit(resource.RLIMIT_FSIZE, (200 << 20, resource.getrlimit(resource.RLIMIT_FSIZE)[1]))


def run(*arguments, given=b"", **options):
    """The status and both outputs, of a process that has no terminal."""
    done = subprocess.run([str(argument) for argument in arguments], input=given, capture_output=True, env=ENVIRONMENT, cwd=WORK,
                          start_new_session=True, timeout=60, **options)
    return done.returncode, done.stdout, done.stderr.decode(errors="replace")


def vintage(*arguments, given=b"", **options):
    return run(PROGRAM, *arguments, given=given, **options)


def set_echo(terminal, shows):
    settings = termios.tcgetattr(terminal)
    settings[3] = settings[3] | termios.ECHO if shows else settings[3] & ~termios.ECHO
    termios.tcsetattr(terminal, termios.TCSANOW, settings)


def wait_until(process, ready):
    """Do not wait forever for a file or a signal handler."""
    end = time.monotonic() + TIMEOUT
    while not ready():
        if process.poll() is not None:
            raise RuntimeError(f"child ended with status {process.returncode} while waiting")
        if time.monotonic() >= end:
            process.kill()
            process.wait()
            raise subprocess.TimeoutExpired(process.args, TIMEOUT)
        time.sleep(0.01)


def at_terminal(*arguments, typed=(), given=b"", hides=True, before_typing=lambda terminal: None, early_input=None,
                wait_for_stderr=False):
    """The same at a terminal, where each line is typed once it is asked for. The last value is what the terminal showed."""
    ours, theirs = pty.openpty()
    if hides:
        set_echo(theirs, False)
    path = os.ttyname(theirs)

    def take_terminal():
        os.setsid()
        os.close(os.open(path, os.O_RDWR))

    process = subprocess.Popen([str(argument) for argument in arguments], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, env=ENVIRONMENT, cwd=WORK, preexec_fn=take_terminal)
    end = time.monotonic() + TIMEOUT
    try:
        # A small encrypted identity may be needed before the first prompt.
        if early_input is not None:
            assert not given and len(early_input) <= fcntl.fcntl(process.stdin, fcntl.F_GETPIPE_SZ)
            process.stdin.write(early_input)
            process.stdin.close()
            process.stdin = None
        if wait_for_stderr:
            wait_until(process, lambda: select.select([process.stderr], [], [], 0)[0])
        shown = b""
        for line in typed:
            while not shown.endswith(b": "):
                if time.monotonic() >= end:
                    raise subprocess.TimeoutExpired(process.args, TIMEOUT)
                if select.select([ours], [], [], 0.05)[0]:
                    shown += os.read(ours, 1000)
                elif process.poll() is not None:
                    break
            if process.poll() is not None:
                break
            before_typing(theirs)
            os.write(ours, line + b"\n")
            shown += b"|"
        output, error = process.communicate(None if early_input is not None else given, timeout=max(0, end - time.monotonic()))
    except BaseException:
        if process.poll() is None:
            process.kill()
        process.wait()
        os.close(theirs)
        os.close(ours)
        raise
    # While it is open, the terminal has no end. So it stays open until nobody else writes to it.
    os.close(theirs)
    os.set_blocking(ours, False)
    try:
        while more := os.read(ours, 1000):
            shown += more
    except OSError:
        pass
    os.close(ours)
    return process.returncode, output, error.decode(errors="replace"), shown


def has_unnamed(folder):
    try:
        os.close(os.open(folder, os.O_WRONLY | os.O_TMPFILE, 0o600))
    except OSError as error:
        print(f"files without a name are not tested here: {error}")
        return False
    return True


def written(name, content):
    path = WORK / name
    path.write_bytes(content)
    return path


def new_key(name, *options):
    path = WORK / name
    status, _, error = vintage("keygen", *options, "-o", path)
    assert status == 0, error
    return path, error.strip().removeprefix("Public key: ")
