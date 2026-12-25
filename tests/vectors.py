"""The shared test vectors of age, CCTV: what each of them says about a file has to be what the program does with it."""

import hashlib
import zlib

from kit import AGE, PROGRAM, VECTORS, at_terminal, check, report, run, vintage, written

STATUS_OF = {"success": 0, "header failure": 1, "armor failure": 1, "payload failure": 1, "no match": 1, "HMAC failure": 1}

names = sorted(path.name for path in VECTORS.iterdir())
check("all vectors are there", len(names), 147)
for name in names:
    head, _, body = (VECTORS / name).read_bytes().partition(b"\n\n")
    fields = {}
    for line in head.decode().split("\n"):
        key, _, value = line.partition(": ")
        fields.setdefault(key, []).append(value)
    if fields.get("compressed") == ["zlib"]:
        body = zlib.decompress(body)
    file = written("vector.age", body)
    arguments = ["--decrypt"]
    if "identity" in fields:
        keys = written("keys.txt", "".join(key + "\n" for key in fields["identity"]).encode())
        keys.chmod(0o600)
        arguments += ["-i", keys]
    if "passphrase" in fields and "identity" not in fields:
        status, output, error, _ = at_terminal(PROGRAM, *arguments, file, typed=[fields["passphrase"][0].encode()])
    else:
        status, output, error = vintage(*arguments, file)

    expect = fields["expect"][0]
    expected = STATUS_OF[expect]
    if expected and output:
        expected = 3
    check(f"{name}: status ({expect}; {error.strip()})", status, expected)
    if expect == "success":
        check(f"{name}: content", hashlib.sha256(output).hexdigest(), fields["payload"][0])
    elif "payload" in fields:
        # age gives a piece before it looks at what follows. This program looks first, so it may give less.
        _, given_by_age, _ = run(AGE, *arguments, file)
        check(f"{name}: the vector is about these bytes", hashlib.sha256(given_by_age).hexdigest(), fields["payload"][0])
        check(f"{name}: what came out is the beginning of that", given_by_age.startswith(output))
    else:
        check(f"{name}: nothing came out", output, b"")
report("vectors")
