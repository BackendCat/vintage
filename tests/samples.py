"""The keys and files that the tests of the program share. Each script gets its own."""

import os

from kit import WORK, check, new_key, vintage, written

PIECE = 65536
keys, recipient = new_key("keys.txt")
old_keys, old_recipient = new_key("old.txt", "-pq=false")
content = os.urandom(3 * PIECE + 100)
plain = written("plain", content)
sealed = vintage("-r", recipient, plain)[1]
file = written("file.age", sealed)
old_file = written("old.age", vintage("-r", old_recipient, plain)[1])
known = {path.name for path in WORK.iterdir()}


def expects(*names):
    """From now on, these files are there too."""
    known.update(names)


def leaves_nothing(what):
    """No file is there that wasn't, and what is read keeps its content."""
    check(f"{what}: nothing is left over", sorted(path.name for path in WORK.iterdir()), sorted(known))
    check(f"{what}: the input stays", (plain.read_bytes(), file.read_bytes()), (content, sealed))
