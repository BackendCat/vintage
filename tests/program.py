"""The options of the program, its statuses, and its keys."""

import calendar
import stat
import time

from kit import AGE, AGE_KEYGEN, ENVIRONMENT, PROGRAM, check, new_key, report, run, vintage, written
from samples import content, expects, file, keys, leaves_nothing, old_file, old_keys, old_recipient, plain, recipient, sealed

def is_wrong(*arguments, word):
    status, output, error = vintage(*arguments)
    check(f"wrong call {arguments}: {error.strip()}", (status, output, word in error), (2, b"", True))
    leaves_nothing(f"wrong call {arguments}")


# ---- The call

status, output, _ = vintage("--help")
check("--help", (status, output[:15]), (0, b"usage: vintage "))
check("--help says the statuses", all(f" {number}  ".encode() in output for number in range(5)))
check("--version", vintage("--version"), (0, b"v0.5.0\n", ""))
is_wrong(word="nobody could open")
is_wrong("--what", word="no option `what`")
is_wrong("-r", word="needs a value")
is_wrong("-e", "-d", word="can't stand together")
is_wrong("-e=yes", word="takes no value")
is_wrong("-p", "-r", recipient, word="a passphrase or recipients")
is_wrong("-d", "-r", recipient, word="a secret key")
is_wrong("-d", "-p", word="is for encrypting")
is_wrong("-d", "-a", word="is for encrypting")
is_wrong("-i", keys, plain, word="`-i` needs")
is_wrong("-r", recipient, "--max-work-factor", "20", word="is for decrypting")
is_wrong("-d", "--max-work-factor", "25", word="from 1 to 24")
is_wrong("-d", "--max-work-factor", "many", word="from 1 to 24")
is_wrong("-r", recipient, "-o", "a", "-o", "b", word="more than one output")
is_wrong("-r", recipient, plain, "-a", word="more than one input")
is_wrong("-d", file, word="-i PATH")
is_wrong("-r", recipient[:-1] + ("q" if recipient[-1] != "q" else "p"), plain, word="typing error")
is_wrong("-r", recipient[:20], plain, word="cut")
is_wrong("-r", "age1\x1b[31m", plain, word="age1?[31m")
is_wrong("-r", old_recipient[:20], plain, word="cut")
is_wrong("-r", "age1yubikey1qwt50d05nh5vutpdzmlg5wn80xq5negm4uj9ghv0snvdd3yysf5yw3rhl3t", plain, word="for a plugin of age")
is_wrong("-r", recipient, "-r", old_recipient, plain, word="Both can't open one file")
is_wrong("-e", "-i", old_keys, "-r", recipient, plain, word="Both can't open one file")
is_wrong("-pq=false", "-r", recipient, plain, word="belong to `keygen`")
is_wrong("keygen", "-pq=no", word="`true` or `false`")
is_wrong("keygen", "-y", "-pq=false", keys, word="for a new key")
is_wrong("-d", old_file, word="-i PATH")
is_wrong("-r", recipient.upper(), plain, word="no public key")
is_wrong("-r", keys.read_text().split("\n")[2], plain, word="this is a secret key")
is_wrong("-r", "ssh-ed25519 AAAA", plain, word="SSH")
is_wrong("keygen", "extra", word="only with `-y`")
is_wrong("keygen", "-", word="only with `-y`")
is_wrong("keygen", "--", "-", word="only with `-y`")
is_wrong("keygen", "-r", recipient, word="takes only")
is_wrong("-r", recipient, "-o", plain, plain, word="the same file")
is_wrong("-d", "-i", keys, "-o", file, "./file.age", word="the same file")
for options in (["-d", "-i", keys, "-o", keys, file], ["-e", "-i", keys, "-o", "keys.txt", plain], ["-R", keys, "-o", keys, plain]):
    is_wrong(*options, word="would be lost")
is_wrong("keygen", "-y", "-o", "./keys.txt", keys, word="the same file")
is_wrong("-R", "-", word="read for two things")
is_wrong("-e", "-i", "-", "-", word="read for two things")
is_wrong("-d", "-i", "-", word="read for two things")
is_wrong("-R", "-", "-R", "-", plain, word="read for two things")
is_wrong("-d", "-i", "/dev/stdin", word="the same pipe")
check("the keys are still there", vintage("-d", "-i", keys, file)[:2], (0, content))

for options in (["-d", "-i", keys], ["--decrypt", "--identity", keys], ["-decrypt", f"-identity={keys}"], ["--decrypt", f"--identity={keys}"]):
    check(f"{options[0]}: long, short and with `=`", vintage(*options, file)[:2], (0, content))
check("`-` is the standard input", vintage("-d", "-i", keys, "-", given=sealed)[:2], (0, content))
check("keys from the standard input", vintage("-d", "-i", "-", file, given=keys.read_bytes())[:2], (0, content))
check("a file that begins with `-`", vintage("-r", recipient, "--", "-none")[2].strip().endswith("-none: No such file or directory (os error 2)"))
version = b"age-encryption.org/v1\n"
for prefix, reason in [(b"", "was cut"), (b"age-", "was cut"), (version, "was cut"), (b"hello", "not a file"),
                       (version + b"wrong\n", "first lines break")]:
    for options in (["-i", plain], ["-o", "nowhere/out"]):
        status, output, error = vintage("-d", *options, given=prefix)
        check(f"reject {prefix!r} before {options[0]}", (status, output, reason in error), (1, b"", True))
status, output, error = vintage("-d", given=version + b"wrong\n")
check("a malformed header includes the compatibility hint", (status, output, "age or rage may still open" in error), (1, b"", True))
after_header = sealed.index(b"\n", sealed.index(b"\n--- ") + 1) + 1
for count in (0, 1, 15):
    status, output, error = vintage("-d", "-i", keys, "-o", "nowhere/out", given=sealed[:after_header + count])
    check(f"only {count} bytes of the nonce", (status, output, "was cut" in error), (1, b"", True))
armored = vintage("-a", "-r", recipient, plain)[1]
check("white space before the text form", vintage("-d", "-i", keys, given=b"\x0b\x0c \t\r\n" + armored)[:2], (0, content))
leaves_nothing("reading")

# ---- A secret key where it doesn't belong

secret = keys.read_text().split("\n")[2]
secret_part = secret.removeprefix("AGE-SECRET-KEY-")
expects("misplaced")
written("misplaced", f"age1{secret}\n".encode())
for given in secret, secret.lower(), f"age1{secret}", f"AGE-PLUGIN-{secret_part}", f"age-plugin-{secret_part}":
    for arguments in (["-r", given, plain], ["-R", given, plain], ["-d", "-i", given, file], ["-r", recipient, given], [f"--{given}"],
                      ["-r", recipient, "-o", f"nowhere/{given}", plain], ["-d", "--max-work-factor", given], ["keygen", f"-pq={given}"]):
        status, output, error = vintage(*arguments)
        check(f"a secret key in {arguments[:-1]}: refused", (status in (1, 2), output, error != ""), (True, b"", True))
        check(f"a secret key in {arguments[:-1]}: not repeated", secret_part[:8].lower() in error.lower(), False)
for arguments in ["-R", "misplaced", plain], ["-d", "-i", "misplaced", file]:
    check(f"a secret key in the file of {arguments}: not repeated", secret_part[:8] in vintage(*arguments)[2], False)
leaves_nothing("a secret key")

# ---- Keys

expects("recipients", "to-file.age", "made.txt")
written("recipients", f"# to me\r\n\n{recipient}\r\n".encode())
for options in (["-R", "recipients"], ["-e", "-i", keys]):
    status, output, error = vintage(*options, "-o", "to-file.age", plain)
    check(f"{options}: encrypted ({error})", (status, output), (0, b""))
    check(f"{options}: decrypted", vintage("-d", "-i", keys, "to-file.age")[:2], (0, content))
status, _, error = vintage("-R", keys, plain)
check("a secret key in a file of recipients", (status, "line 3: this is a secret key" in error, "AGE-SECRET" in error), (1, True, False))
status, _, error = vintage("-d", "-i", "recipients", file)
check("a public key in a file of secret ones", (status, "line 3: this is a public key" in error), (1, True))

both = keys.read_bytes() + old_keys.read_bytes()
for name, encrypted in ("new", file), ("old", old_file):
    check(f"a file with keys of both kinds opens the {name} one", vintage("-d", "-i", "-", encrypted, given=both)[:2], (0, content))
check("the public keys of both kinds", vintage("keygen", "-y", given=both)[:2], (0, f"{recipient}\n{old_recipient}\n".encode()))
check("public keys from stdin with a dash", vintage("keygen", "-y", "-", given=both)[:2], (0, f"{recipient}\n{old_recipient}\n".encode()))
for wrong, encrypted in (old_keys, file), (keys, old_file):
    status, output, error = vintage("-d", "-i", wrong, encrypted)
    check("a key of the other kind", (status, output, "none of these keys opens it" in error), (1, b"", True))

second, _ = new_key("second.txt")
expects("second.txt", "two.txt")
status, for_two, _ = vintage("-e", "-i", written("two.txt", keys.read_bytes() + second.read_bytes()), plain)
check("encrypting with a file of two keys", (status, [vintage("-d", "-i", key, given=for_two)[:2] for key in (keys, second)]), (0, 2 * [(0, content)]))

made, public = new_key("made.txt")
check("a new file of keys is for its owner alone", stat.S_IMODE(made.stat().st_mode), 0o600)
text = made.read_text().split("\n")
age_in_seconds = time.time() - calendar.timegm(time.strptime(text[0], "# created: %Y-%m-%dT%H:%M:%SZ"))
check("a new file of keys says when it was made", -2 < age_in_seconds < 60, True)
check("a new file of keys has the lines of age-keygen", [text[0][:12], text[1], text[2][:19], text[3:]],
      ["# created: 2", f"# public key: {public}", "AGE-SECRET-KEY-PQ-1", [""]])
text_of_old = old_keys.read_text().split("\n")
check("a key of the old kind", (text_of_old[2][:16], old_recipient[:4], len(old_recipient)), ("AGE-SECRET-KEY-1", "age1", 62))
check("the public key of a file", vintage("keygen", "-y", made)[:2], (0, f"{public}\n".encode()))
check("the public key of a file, says age-keygen", run(AGE_KEYGEN, "-y", made)[:2], (0, f"{public}\n".encode()))
status, _, error = vintage("keygen", "-o", made)
check("a file of keys is never replaced", (status, "is not replaced" in error, made.read_text().split("\n")), (1, True, text))
status, _, error = vintage("keygen", "-y", "-o", made, old_keys)
check("nor by public keys", (status, "is not replaced" in error, made.read_text().split("\n")), (1, True, text))
status, output, error = vintage("keygen")
check("a key to the standard output", (status, output.count(b"\n"), error.startswith("Public key: age1")), (0, 3, True))
made.chmod(0o644)
status, output, error = vintage("-e", "-i", made, plain)
check("others may read the keys", (status, "warning: others on this computer may read" in error), (0, True))
made.chmod(0o600)
check("only the owner may read them", vintage("-e", "-i", made, plain)[2], "")
status, _, error = run(PROGRAM, "-r", recipient, plain)
check("silent", error, "")
ENVIRONMENT.pop("AGE_PQC_WARNINGS")
check("the warning when encrypting", "quantum" in vintage("-r", old_recipient, plain)[2])
check("the warning when decrypting", "quantum" in vintage("-d", "-i", old_keys, old_file)[2])
check("no warning when encrypting", vintage("-r", recipient, plain)[2], "")
check("no warning when decrypting", vintage("-d", "-i", keys, file)[2], "")
for value, encrypts, decrypts in ("YES", 1, 1), ("ALLOW_ONLY_DECRYPT", 1, 0), ("ALLOW_INSECURE", 0, 0), ("NO", 2, 2):
    ENVIRONMENT["AGE_PQC_REQUIRED"] = value
    statuses = [vintage("-r", old_recipient, plain)[0], vintage("-d", "-i", old_keys, old_file)[0]]
    check(f"keys of the old kind with AGE_PQC_REQUIRED={value}", statuses, [encrypts, decrypts])
    check(f"keys of the new kind with AGE_PQC_REQUIRED={value}", vintage("-d", "-i", keys, file)[:2], (0, content))
ENVIRONMENT.pop("AGE_PQC_REQUIRED")
ENVIRONMENT["AGE_PQC_WARNINGS"] = "SILENCE_I_KNOW_ITS_NOT_SAFE"

# ---- Many recipients

expects("many", "more")
line = f"{old_recipient}\n".encode()
written("many", 1024 * line)
written("more", 1025 * line)
status, output, _ = vintage("-R", "many", plain)
check("1024 recipients", (status, output.count(b"-> X25519")), (0, 1024))
check("1024 recipients: age reads it", run(AGE, "-d", "-i", old_keys, given=output)[:2], (0, content))
status, output, error = vintage("-R", "more", plain)
check("1025 recipients", (status, output, "1024 recipients at most" in error), (1, b"", True))
leaves_nothing("keys")
report("program")
