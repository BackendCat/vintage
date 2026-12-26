"""Whole lives by chance of a folder with files, encrypted files and keys: `vintage` writes new ones and over old ones, several at once, gets killed or
interrupted at any moment, meets a limit for the size of files, or is an older release for a while.

- Under each name is what was there before or all of what a call wrote, never a part.
- A file that was there and is no output stays. `keygen` never replaces anything.
- What a call says is true: with status 0 the new content is there, with 1 it isn't.
- Nothing is beside the files, but for a whole file if a call was killed that replaces one. That holds where the file system has files without a name.

Usage: VINTAGE=PROGRAM lives.py [SEED [LIVES [OLDER]]]. An older release may leave parts behind."""

import collections
import os
import random
import resource
import signal
import subprocess
import sys
import time

from kit import ENVIRONMENT, PROGRAM, WORK

FIRST, LIVES = (int(word) for word in (sys.argv[1:3] + ["1", "50"][len(sys.argv[1:3]):]))
OLDER = sys.argv[3:]
NAMES = ["a", "b", "c", "d"]
stats = collections.Counter()


def has_unnamed():
    try:
        os.close(os.open(WORK, os.O_WRONLY | os.O_TMPFILE, 0o600))
        return True
    except OSError:
        return False


class Life:
    def __init__(self, seed):
        self.chance, self.folder = random.Random(seed), WORK / f"life{seed}"
        self.folder.mkdir()
        (self.folder / "keys").write_bytes(self.run(PROGRAM, "keygen")[1])
        self.recipient = self.run(PROGRAM, "keygen", "-y", "keys")[1].decode().strip()
        # What may be under each name: the plain content that the bytes stand for, by the bytes.
        self.there = {name: None for name in NAMES}
        self.may_leave = 0

    def run(self, *arguments, given=b""):
        done = subprocess.run(arguments, input=given, capture_output=True, env=ENVIRONMENT, cwd=self.folder)
        return done.returncode, done.stdout, done.stderr

    def call(self, target, share):
        """A call that writes to `target`, how much of its input it gets, and how to tell that all of it is there."""
        chance = self.chance
        program = chance.choice(OLDER) if OLDER and chance.random() < 0.25 else PROGRAM
        content = chance.randbytes(chance.choice([0, 100, 70000, 700000]))
        cut = int(len(content) * share)
        kind = chance.choice(["encrypt", "decrypt", "keygen"])
        if kind == "keygen":
            return program, kind, ["keygen", "-o", target], b"", self.is_key_file
        if kind == "encrypt":
            # It can't know that its input was cut, if that ends before the signal comes.
            wholes = (0, content), (0, content[:cut])
            return program, kind, ["-r", self.recipient, "-o", target], content, lambda found: self.run(PROGRAM, "-d", "-i", "keys", given=found)[:2] in wholes
        sealed = self.run(PROGRAM, "-r", self.recipient, given=content)[1]
        return program, kind, ["-d", "-i", "keys", "-o", target], sealed, content.__eq__

    def is_key_file(self, found):
        return found.endswith(b"\n") and self.run(PROGRAM, "keygen", "-y", given=found)[0] == 0

    def step(self):
        chance = self.chance
        begun, limit = [], chance.choice([None] * 5 + [50000])
        for target in chance.choices(NAMES, k=chance.choice([1, 1, 2, 3])):
            share = chance.random() if chance.random() < 0.4 else 1
            program, kind, arguments, given, is_whole = self.call(target, share)
            process = subprocess.Popen([program, *arguments], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ENVIRONMENT, cwd=self.folder,
                                       preexec_fn=limit and (lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))))
            begun.append((program, kind, target, process, is_whole, given[:int(len(given) * share)], share < 1))
        ends = {}
        for at, (_, _, _, process, _, given, is_cut) in enumerate(begun):
            try:
                process.stdin.write(given)
                process.stdin.flush()
                if is_cut:
                    time.sleep(chance.choice([0, 0.0005, 0.002, 0.01]))
                    if chance.random() < 0.5:
                        process.stdin.close()
                        time.sleep(chance.choice([0, 0.0002, 0.001]))
                    ends[at] = chance.choice([signal.SIGKILL, signal.SIGKILL, signal.SIGTERM])
                    process.send_signal(ends[at])
            except BrokenPipeError:
                pass
        keys_made = set()
        candidates = {name: [(None, found, None)] for name, found in self.there.items()}
        for at, (program, kind, target, process, is_whole, _, _) in enumerate(begun):
            try:
                error = process.communicate()[1]
            except (BrokenPipeError, ValueError):
                error = process.stderr.read()
            status = process.wait()
            stats[f"{kind}: status {status}"] += 1
            assert at in ends or limit or status == 0 or b"is not replaced" in error or b"is there already" in error, (status, error)
            if kind == "keygen" and status == 0:
                assert self.there[target] is None and target not in keys_made, "keygen replaced a file"
                keys_made.add(target)
            if status in (0, 4) or status < 0:
                candidates[target].append((status, None, is_whole))
            if status < 0:
                self.may_leave += 1 if program == PROGRAM else 1000
        self.look(candidates)

    def look(self, candidates):
        for name, ways in candidates.items():
            path = self.folder / name
            found = path.read_bytes() if path.exists() else None
            is_old = found == self.there[name]
            must_change = any(status == 0 for status, _, _ in ways)
            is_new = found is not None and any(is_whole and is_whole(found) for _, _, is_whole in ways)
            assert is_new or is_old and not must_change, f"{name} has {'nothing' if found is None else f'{len(found)} bytes'}, after {[way[0] for way in ways[1:]]}"
            self.there[name] = found
        beside = [path for path in self.folder.iterdir() if path.name not in [*NAMES, "keys"]]
        if HAS_UNNAMED:
            for path in beside:
                found = path.read_bytes()
                assert self.may_leave >= 1000 or any(is_whole and is_whole(found) for ways in candidates.values() for _, _, is_whole in ways), "a part is left over"
        assert len(beside) <= self.may_leave, "a file is left over, and nothing was killed"
        for path in beside:
            stats["files left over"] += 1
            path.unlink()
        self.may_leave = 0


HAS_UNNAMED = has_unnamed()
for seed in range(FIRST, FIRST + LIVES):
    life = Life(seed)
    for number in range(20):
        try:
            life.step()
        except AssertionError as error:
            sys.exit(f"the life {seed}, step {number}: {error}")
    stats["lives"] += 1
print(f"from the life {FIRST} on, {'with' if HAS_UNNAMED else 'without'} files that have no name:", ", ".join(f"{number} {what}" for what, number in sorted(stats.items())))
