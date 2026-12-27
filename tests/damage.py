"""No file that was damaged or put together anew opens, and what comes out before that is known is the beginning of the content."""

import os
import random
import resource

from kit import PROGRAM, at_terminal, check, new_key, report, vintage, written

PIECE = 65536
SEALED = PIECE + 16
seed = int(os.environ.get("VINTAGE_SEED", random.randrange(2**32)))
print(f"VINTAGE_SEED={seed}")
chance = random.Random(seed)

content = chance.randbytes(3 * PIECE + 1000)


def sealed(text, recipient, *arguments):
    status, output, error = vintage(*arguments, "-r", recipient, given=text)
    assert status == 0, error
    return output


def is_refused(name, file, keys):
    status, output, error = vintage("-d", "-i", keys, given=file)
    check(f"{name}: refused ({error.strip()})", status, 3 if output else 1)
    check(f"{name}: what came out is the beginning", content.startswith(output))
    written("old", b"old")
    status, output, _ = vintage("-d", "-i", keys, "-o", "old", given=file)
    check(f"{name}: refused with an output", (status, output), (1, b""))
    check(f"{name}: the old file stays", written("old2", b"").with_name("old").read_bytes(), b"old")


def damage(*options):
    keys, recipient = new_key(f"keys{len(options)}.txt", *options)
    other_keys, other_recipient = new_key(f"other{len(options)}.txt", *options)
    file = sealed(content, recipient)
    head = file.index(b"\n--- ") + 49
    payload = head + 16
    pieces = [file[at:at + SEALED] for at in range(payload, len(file), SEALED)]
    check("the file has these pieces", (len(pieces), file[:payload] + b"".join(pieces)), (4, file))

    for at in sorted({*range(0, head + 20), payload, len(file) - 1, *(chance.randrange(len(file)) for _ in range(150))}):
        changed = bytearray(file)
        changed[at] ^= 1 << chance.randrange(8)
        is_refused(f"a bit of byte {at}", bytes(changed), keys)
    for size in sorted({0, 1, 21, 22, head - 1, head, head + 15, payload, payload + 15, payload + SEALED - 1, payload + SEALED,
                        payload + SEALED + 1, len(file) - 16, len(file) - 1, *(chance.randrange(len(file)) for _ in range(100))}):
        is_refused(f"cut to {size} bytes", file[:size], keys)
    for more in b"\0", b"\n", bytes(16), chance.randbytes(100), pieces[3], file:
        is_refused(f"{len(more)} bytes behind the end", file + more, keys)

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
        is_refused(name, start + b"".join(order), keys)

    again = sealed(content, recipient)
    check("the same content is never encrypted the same", again[head:] != file[head:])
    is_refused("the header of another file", again[:head] + file[head:], keys)
    is_refused("the payload of another file", file[:payload] + again[payload:], keys)
    is_refused("a piece of another file", file[:payload + SEALED] + again[payload + SEALED:], keys)
    shares = {part for text in (file, again) for part in text[:head].split(b"\n") if part.startswith(b"->")}
    check("no share is used twice", len(shares), 2)

    lines = file[:head].split(b"\n")
    is_refused("a stanza twice", b"\n".join(lines[:3] + lines[1:3] + lines[3:]) + file[head:], keys)
    other = sealed(content, recipient, "-r", other_recipient)[:head].split(b"\n")
    is_refused("a stanza from another file", b"\n".join(lines[:3] + other[1:3] + lines[3:]) + file[head:], keys)

    text = sealed(content, recipient, "--armor")
    for at in (chance.randrange(len(text)) for _ in range(100)):
        changed = bytearray(text)
        changed[at] ^= 1 << chance.randrange(8)
        is_refused(f"text: a bit of byte {at}", bytes(changed), keys)
    for size in (chance.randrange(len(text) - 1) for _ in range(50)):
        is_refused(f"text: cut to {size} bytes", text[:size], keys)

    status, _, error = vintage("-d", "-i", other_keys, given=file)
    check("another key", (status, "none of these keys opens it" in error), (1, True))


def many_kinds():
    """A header with a hundred thousand kinds of recipients took 11 seconds, and all of them were shown."""
    keys, _ = new_key("kinds.txt")
    share = b"-> X25519 " + b"A" * 43 + b"\n" + b"A" * 43 + b"\n"
    ways = "It is encrypted in ways that this program doesn't have, and age or a plugin of it may: "
    for count, shown in (3, "k0, k1, k2"), (8, "k0, k1, k2, k3, k4, k5, k6, k7"), (100_000, "k0, k1, k2, k3, k4, k5, k6, k7, and others"):
        kinds = b"".join(b"-> k%d\n\n" % number for number in range(count))
        file = b"age-encryption.org/v1\n-> k0\n\n" + share + kinds + b"--- " + b"A" * 43 + b"\n" + bytes(116)
        before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime
        status, output, error = vintage("-d", "-i", keys, given=file)
        took = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime - before
        check(f"{count} kinds: refused", (status, output), (1, b""))
        check(f"{count} kinds: named", error.strip().partition("damaged. ")[2], ways + shown)
        check(f"{count} kinds: in 2 seconds", took < 2 or took, True)


    # A one-page pipe makes the same long header arrive in hundreds of parts.
    file = b"age-encryption.org/v1\n" + b"-> toy\n\n" * 192_000 + b"--- " + b"A" * 43 + b"\n" + bytes(40)
    before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime
    status, output, error = vintage("-d", given=file, pipesize=4096)
    took = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime - before
    check("a long header in short reads", (status, output, "encrypted in ways" in error), (1, b"", True))
    check("a long header in short reads in one second", took < 1 or took, True)


damage()
damage("-pq=false")
many_kinds()
word = b"right"
written("content", content)
check("encrypted", at_terminal(PROGRAM, "-p", "-o", "word.age", "content", typed=[word, word])[0], 0)
status, output, error, _ = at_terminal(PROGRAM, "-d", "word.age", typed=[b"wrong"])
check("another passphrase", (status, output, "the passphrase is wrong" in error), (1, b"", True))
report("damage")
