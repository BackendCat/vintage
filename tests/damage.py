"""No file that was damaged or put together anew opens, and what comes out before that is known is the beginning of the content."""

import os
import random

from kit import PROGRAM, at_terminal, check, new_key, report, vintage, written

PIECE = 65536
SEALED = PIECE + 16
seed = int(os.environ.get("VINTAGE_SEED", random.randrange(2**32)))
print(f"VINTAGE_SEED={seed}")
chance = random.Random(seed)

keys, recipient = new_key("keys.txt")
other_keys, other_recipient = new_key("other.txt")
content = chance.randbytes(3 * PIECE + 1000)


def sealed(text, *arguments):
    status, output, error = vintage(*arguments, "-r", recipient, given=text)
    assert status == 0, error
    return output


def is_refused(name, file):
    status, output, error = vintage("-d", "-i", keys, given=file)
    check(f"{name}: refused ({error.strip()})", status, 3 if output else 1)
    check(f"{name}: what came out is the beginning", content.startswith(output))
    written("old", b"old")
    status, output, _ = vintage("-d", "-i", keys, "-o", "old", given=file)
    check(f"{name}: refused with an output", (status, output), (1, b""))
    check(f"{name}: the old file stays", written("old2", b"").with_name("old").read_bytes(), b"old")


file = sealed(content)
head = file.index(b"\n--- ") + 49
payload = head + 16
pieces = [file[at:at + SEALED] for at in range(payload, len(file), SEALED)]
check("the file has these pieces", (len(pieces), file[:payload] + b"".join(pieces)), (4, file))

for at in sorted({*range(0, head + 20), payload, len(file) - 1, *(chance.randrange(len(file)) for _ in range(150))}):
    changed = bytearray(file)
    changed[at] ^= 1 << chance.randrange(8)
    is_refused(f"a bit of byte {at}", bytes(changed))
for size in sorted({0, 1, 21, 22, head - 1, head, head + 15, payload, payload + 15, payload + SEALED - 1, payload + SEALED,
                    payload + SEALED + 1, len(file) - 16, len(file) - 1, *(chance.randrange(len(file)) for _ in range(100))}):
    is_refused(f"cut to {size} bytes", file[:size])
for more in b"\0", b"\n", bytes(16), chance.randbytes(100), pieces[3], file:
    is_refused(f"{len(more)} bytes behind the end", file + more)

start, (first, second, third, last) = file[:payload], pieces
for name, order in {
    "two pieces swapped": (second, first, third, last),
    "a piece twice": (first, first, second, third, last),
    "a piece missing": (first, third, last),
    "the first piece missing": (second, third, last),
    "the last piece missing": (first, second, third),
    "the last piece twice": (first, second, third, last, last),
    "the last piece in front": (last, first, second, third),
    "only the last piece": (last,),
    "no piece": (),
}.items():
    is_refused(name, start + b"".join(order))

again = sealed(content)
check("the same content is never encrypted the same", again[head:] != file[head:])
is_refused("the header of another file", again[:head] + file[head:])
is_refused("the payload of another file", file[:payload] + again[payload:])
is_refused("a piece of another file", file[:payload + SEALED] + again[payload + SEALED:])
shares = {part for text in (file, again) for part in text[:head].split(b"\n") if part.startswith(b"->")}
check("no share is used twice", len(shares), 2)

lines = file[:head].split(b"\n")
is_refused("a stanza twice", b"\n".join(lines[:3] + lines[1:3] + lines[3:]) + file[head:])
other = sealed(content, "-r", other_recipient)[:head].split(b"\n")
is_refused("a stanza from another file", b"\n".join(lines[:3] + other[1:3] + lines[3:]) + file[head:])

text = sealed(content, "--armor")
for at in (chance.randrange(len(text)) for _ in range(100)):
    changed = bytearray(text)
    changed[at] ^= 1 << chance.randrange(8)
    is_refused(f"text: a bit of byte {at}", bytes(changed))
for size in (chance.randrange(len(text) - 1) for _ in range(50)):
    is_refused(f"text: cut to {size} bytes", text[:size])

status, _, error = vintage("-d", "-i", other_keys, given=file)
check("another key", (status, "none of these keys opens it" in error), (1, True))
word = b"right"
written("content", content)
check("encrypted", at_terminal(PROGRAM, "-p", "-o", "word.age", "content", typed=[word, word])[0], 0)
status, output, error, _ = at_terminal(PROGRAM, "-d", "word.age", typed=[b"wrong"])
check("another passphrase", (status, output, "the passphrase is wrong" in error), (1, b"", True))
report("damage")
