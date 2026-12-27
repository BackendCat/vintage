"""A large file in little memory."""

import os
import subprocess
from pathlib import Path

from kit import ENVIRONMENT, PROGRAM, WORK, check, new_key, report, vintage, written

keys, recipient = new_key("keys.txt")
LARGE = 1 << 30


def peak_of(process):
    """In KiB."""
    return int(Path(f"/proc/{process.pid}/status").read_text().split("VmHWM:")[1].split()[0])


options = {"env": ENVIRONMENT, "cwd": WORK, "stdout": subprocess.PIPE}
for form in ([], ["--armor"]):
    zeros = subprocess.Popen(["head", "-c", str(LARGE), "/dev/zero"], stdout=subprocess.PIPE)
    writer = subprocess.Popen([PROGRAM, *form, "-r", recipient], stdin=zeros.stdout, **options)
    # Let a writer see the broken pipe if its reader stops early.
    zeros.stdout.close()
    reader = subprocess.Popen([PROGRAM, "-d", "-i", keys], stdin=writer.stdout, **options)
    writer.stdout.close()
    count, is_zero, peaks = 0, True, []
    while part := reader.stdout.read(1 << 20):
        count, is_zero = count + len(part), is_zero and part.count(0) == len(part)
        if count == LARGE >> 1:
            peaks = [peak_of(process) for process in (writer, reader)]
    check(f"1 GiB {form}", (count, is_zero), (LARGE, True))
    check(f"1 GiB {form}: the statuses", (zeros.wait(), writer.wait(), reader.wait()), (0, 0, 0))
    check(f"1 GiB {form}: less than 8 MiB of memory ({peaks} KiB)", len(peaks) == 2 and max(peaks) < 8 << 10)

written("many", 1024 * f"{recipient}\n".encode())
with subprocess.Popen([PROGRAM, "-R", "many"], stdin=subprocess.PIPE, **options) as writer:
    # It waits for the content now.
    start = os.read(writer.stdout.fileno(), 100)
    peak = peak_of(writer)
    rest = writer.communicate(b"hello")[0]
check("1024 recipients: the writer finished", writer.returncode, 0)
check(f"1024 recipients: less than 16 MiB of memory ({peak} KiB)", peak < 16 << 10)
check("1024 recipients: it opens", vintage("-d", "-i", keys, given=start + rest)[:2], (0, b"hello"))
report("large")
