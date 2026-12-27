"""What this program writes, age and rage read, and the other way round: at sizes around the borders of the pieces and others
by chance."""

import os
import random
import subprocess

from kit import AGE, ENVIRONMENT, PROGRAM, RAGE, WORK, at_terminal, check, new_key, report, run, vintage, written

PIECE = 65536
seed = int(os.environ.get("VINTAGE_SEED", random.randrange(2**32)))
print(f"VINTAGE_SEED={seed}")
chance = random.Random(seed)

KINDS = {"MLKEM768-X25519": [], "X25519": ["-pq=false"]}
sizes = [0, 1, 15, 16, 17, 47, 48, 49, 63, 64, 65]
sizes += [pieces * PIECE + more for pieces in (1, 2, 3) for more in (-17, -16, -15, -1, 0, 1, 15, 16, 17)]
sizes += [chance.randrange(5 * PIECE) for _ in range(25)]


def in_parts(arguments, content):
    """The output of the program when its input comes through a pipe in parts of any length."""
    process = subprocess.Popen([str(argument) for argument in arguments], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               env=ENVIRONMENT, cwd=WORK, bufsize=0)
    writer = os.fork()
    if writer == 0:
        # The parent owns the directory that kit removes at exit.
        sent = 1
        try:
            process.stdout.close()
            at = 0
            while at < len(content):
                count = chance.choice([1, 7, 100, 4096, 65535, 65536, 65552, 70000])
                at += process.stdin.write(content[at:at + count])
            sent = 0
        finally:
            os._exit(sent)
    process.stdin.close()
    output = process.stdout.read()
    status = process.wait()
    _, sent = os.waitpid(writer, 0)
    return status or os.waitstatus_to_exitcode(sent), output


check("exit status with split input", in_parts(["/bin/sh", "-c", "printf test; exit 7"], b""), (7, b"test"))
status, _ = in_parts(["/bin/true"], bytes(2 << 20))
check("a closed pipe fails and leaves the parent directory alone", (status != 0, WORK.is_dir()), (True, True))
for kind, options in KINDS.items():
    keys, recipient = new_key(f"{kind}.txt", *options)
    other_keys, other_recipient = new_key(f"other-{kind}.txt", *options)
    for size in sizes:
        content = chance.randbytes(size)
        file = written("content", content)
        for form in ([], ["--armor"]):
            what = f"{kind}, {size} bytes{' as text' if form else ''}"
            status, sealed, error = vintage(*form, "-r", recipient, "-r", other_recipient, file)
            check(f"{what}: encrypted ({error})", status, 0)
            path = written("ours.age", sealed)
            for name, program in ("age", AGE), ("rage", RAGE), ("this program", PROGRAM):
                check(f"{what}: {name} reads it", run(program, "-d", "-i", keys, path)[:2], (0, content))
            check(f"{what}: the other key reads it", vintage("-d", "-i", other_keys, path)[:2], (0, content))
            for name, program in ("age", AGE), ("rage", RAGE):
                status, sealed, error = run(program, *form, "-r", other_recipient, "-r", recipient, file)
                check(f"{what}: {name} encrypts ({error})", status, 0)
                check(f"{what}: this program reads what {name} wrote", vintage("-d", "-i", keys, given=sealed)[:2], (0, content))
            status, sealed = in_parts([PROGRAM, *form, "-r", recipient], content)
            check(f"{what}: encrypted in parts", status, 0)
            check(f"{what}: decrypted in parts", in_parts([PROGRAM, "-d", "-i", keys], sealed), (0, content))
            check(f"{what}: age reads what was encrypted in parts", run(AGE, "-d", "-i", keys, given=sealed)[:2], (0, content))

word = "a pass phrase, \u043f\u0430\u0440\u043e\u043b\u044c".encode()
content = chance.randbytes(2 * PIECE + 5)
file = written("content", content)
sealed = at_terminal(PROGRAM, "-p", "-o", "passphrase.age", file, typed=[word, word])
check("a passphrase: encrypted", sealed[:3], (0, b"", ""))
check("a passphrase: age reads it", at_terminal(AGE, "-d", "passphrase.age", typed=[word])[:2], (0, content))
check("a passphrase: this program reads it", at_terminal(PROGRAM, "-d", "passphrase.age", typed=[word])[:2], (0, content))
check("a passphrase: age encrypts", at_terminal(AGE, "-p", "-o", "age.age", file, typed=[word, word])[0], 0)
check("a passphrase: this program reads what age wrote", at_terminal(PROGRAM, "-d", "age.age", typed=[word])[:2], (0, content))
report("compare")
