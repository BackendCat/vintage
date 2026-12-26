"""How the program behaves: its options, its statuses, where the output goes, and what is left when something goes wrong."""

import calendar
import os
import resource
import signal
import stat
import subprocess
import time
from pathlib import Path

from kit import AGE_KEYGEN, ENVIRONMENT, PROGRAM, SCRIPT, WORK, at_terminal, check, new_key, report, run, vintage, written

PIECE = 65536
keys, recipient = new_key("keys.txt")
old_keys, old_recipient = new_key("old.txt", "-pq=false")
content = os.urandom(3 * PIECE + 100)
plain = written("plain", content)
status, sealed, _ = vintage("-r", recipient, plain)
file = written("file.age", sealed)
old_file = written("old.age", vintage("-r", old_recipient, plain)[1])
listed = sorted(path.name for path in WORK.iterdir())


def leaves_nothing(what):
    """No file is there that wasn't, and each has its old content."""
    now = sorted(path.name for path in WORK.iterdir())
    check(f"{what}: nothing is left over", now, listed)
    check(f"{what}: the input stays", (plain.read_bytes(), file.read_bytes()), (content, sealed))


def is_wrong(*arguments, word):
    status, output, error = vintage(*arguments)
    check(f"wrong call {arguments}: {error.strip()}", (status, output, word in error), (2, b"", True))
    leaves_nothing(f"wrong call {arguments}")


# ---- The call

status, output, _ = vintage("--help")
check("--help", (status, output[:15]), (0, b"usage: vintage "))
check("--help says the statuses", all(f" {number}  ".encode() in output for number in range(4)))
check("--version", vintage("--version"), (0, b"v0.1.0\n", ""))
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
is_wrong("keygen", "-r", recipient, word="takes only")
is_wrong("-r", recipient, "-o", plain, plain, word="the same file")
is_wrong("-d", "-i", keys, "-o", file, "./file.age", word="the same file")
for options in (["-d", "-i", keys, "-o", keys, file], ["-e", "-i", keys, "-o", "keys.txt", plain], ["-R", keys, "-o", keys, plain]):
    is_wrong(*options, word="would be lost")
is_wrong("keygen", "-y", "-o", "./keys.txt", keys, word="the same file")
check("the keys are still there", vintage("-d", "-i", keys, file)[:2], (0, content))

for options in (["-d", "-i", keys], ["--decrypt", "--identity", keys], ["-decrypt", f"-identity={keys}"], ["--decrypt", f"--identity={keys}"]):
    check(f"{options[0]}: long, short and with `=`", vintage(*options, file)[:2], (0, content))
check("`-` is the standard input", vintage("-d", "-i", keys, "-", given=sealed)[:2], (0, content))
check("keys from the standard input", vintage("-d", "-i", "-", file, given=keys.read_bytes())[:2], (0, content))
check("a file that begins with `-`", vintage("-r", recipient, "--", "-none")[2].strip().endswith("-none: No such file or directory (os error 2)"))
leaves_nothing("reading")

# ---- Keys

listed = sorted([*listed, "recipients", "to-file.age", "made.txt"])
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
for wrong, encrypted in (old_keys, file), (keys, old_file):
    status, output, error = vintage("-d", "-i", wrong, encrypted)
    check("a key of the other kind", (status, output, "none of these keys opens it" in error), (1, b"", True))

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
check("a file of keys is never replaced", (status, "never replaced" in error, made.read_text().split("\n")), (1, True, text))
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
leaves_nothing("keys")

# ---- Passphrases

listed = sorted([*listed, "word.age"])
result = at_terminal(PROGRAM, "-p", "-o", "word.age", plain, typed=[b"word", b"word"])
check("a passphrase: typed twice", (result[0], result[3].count(b": |")), (0, 2))
status, output, error, shown = at_terminal(SCRIPT, "-d", "word.age", typed=[b"word"], hides=False)
check("a passphrase: vintage.sh hides it", (status, output == content, b"word" in shown), (0, True, False))
status, output, error, _ = at_terminal(PROGRAM, "-d", "word.age", hides=False)
check("a passphrase: never at a terminal that shows it", (status, output, "vintage.sh" in error), (1, b"", True))
status, _, error = vintage("-d", "word.age")
check("a passphrase: without a terminal", (status, "there is none" in error), (1, True))
for typed, words in (([b""], "is empty"), ([b"one", b"two"], "not the same")):
    status, _, error, _ = at_terminal(PROGRAM, "-p", "-o", "never.age", plain, typed=typed)
    check(f"a passphrase: {words}", (status, words in error), (1, True))
status, _, error = vintage("-d", "-i", keys, "word.age")
check("a passphrase and keys", (status, "leave `-i` out" in error), (2, True))
status, _, error, _ = at_terminal(PROGRAM, "-d", "--max-work-factor", "17", "word.age", typed=[b"word"])
check("a passphrase that costs too much", (status, "--max-work-factor 18" in error, "256 MiB" in error), (1, True, True))
leaves_nothing("passphrases")

# ---- Where the output goes

listed = sorted([*listed, "out", "link", "folder"])
out = written("out", b"old")
out.chmod(0o640)
check("over an old file", vintage("-d", "-i", keys, "-o", out, file)[:2], (0, b""))
check("over an old file: its content and mode", (out.read_bytes(), stat.S_IMODE(out.stat().st_mode)), (content, 0o640))
subprocess.run(["setfacl", "-m", "u:1:r", out], check=True)
rights = run("getfacl", "-c", out)[1]
check("over an old file with an access list", vintage("-d", "-i", keys, "-o", out, file)[:2], (0, b""))
check("over an old file: its access list", (b"user:bin:r--" in rights or b"user:daemon:r--" in rights, run("getfacl", "-c", out)[1]), (True, rights))
subprocess.run(["setfacl", "-b", out], check=True)
other_groups = [group for group in os.getgroups() if group != os.getgid()]
if other_groups:
    os.chown(out, -1, other_groups[0])
    check("over an old file of another group", vintage("-d", "-i", keys, "-o", out, file)[:2], (0, b""))
    check("over an old file: its group", (out.stat().st_gid, stat.S_IMODE(out.stat().st_mode)), (other_groups[0], 0o640))
out.unlink()
for arguments, mode in ((["-d", "-i", keys, "-o", out, file], 0o600), (["-r", recipient, "-o", out, plain], 0o644)):
    check(f"a new file, {arguments[0]}", (vintage(*arguments, preexec_fn=lambda: os.umask(0o022))[0], stat.S_IMODE(out.stat().st_mode)), (0, mode))
    out.unlink()
written("out", b"old").chmod(0o640)
(WORK / "link").symlink_to("out")
out.write_bytes(b"old")
check("through a link", vintage("-d", "-i", keys, "-o", "link", file)[:2], (0, b""))
check("through a link: it stays one", ((WORK / "link").is_symlink(), out.read_bytes()), (True, content))
out.write_bytes(b"old")
folder = WORK / "folder"
folder.mkdir()
status, _, error = vintage("-d", "-i", keys, "-o", folder, file)
check("the output is a folder", (status, "directory" in error), (1, True))
status, _, error = vintage("-d", "-i", keys, "-o", "nowhere/out", file)
check("the output is in no folder", (status, "nowhere" in error), (1, True))
(folder / "old").write_bytes(b"old")
folder.chmod(0o500)
for name in "new", "old":
    status, _, error = vintage("-d", "-i", keys, "-o", folder / name, file)
    check(f"a folder that can't be written: {name}", (status, "no new file can be made" in error), (1, True))
folder.chmod(0o700)
check("a folder that can't be written: nothing changed", [(path.name, path.read_bytes()) for path in folder.iterdir()], [("old", b"old")])
(folder / "old").chmod(0o400)
status, _, error = vintage("-d", "-i", keys, "-o", folder / "old", file)
check("a file that is protected", (status, (folder / "old").read_bytes()), (1, b"old"))
status, _, error = vintage("-r", recipient, "-o", "/dev/null", plain)
check("the output is a device", (status, stat.S_ISCHR(os.stat("/dev/null").st_mode)), (0, True))
status, _, error = vintage("-d", "-i", keys, "-o", "/dev/full", file)
check("a device that is full", (status, "Throw it away" in error), (3, True))
status, _, error = run("sh", "-c", f'"$VINTAGE" -r {recipient} plain > /dev/full')
check("the standard output is full", (status, "Throw it away" in error), (3, True))

os.mkfifo(WORK / "pipe")
reader = subprocess.Popen(["cat", WORK / "pipe"], stdout=subprocess.PIPE)
status, _, _ = vintage("-d", "-i", keys, "-o", "pipe", file)
check("the output is a pipe with a name", (status, reader.communicate()[0]), (0, content))
(WORK / "pipe").unlink()
status, _, error = run("sh", "-c", f'{{ "$VINTAGE" -d -i keys.txt file.age; echo "ends with $?" >&2; }} | head -c 10 > /dev/null')
check("the reader goes away", ("ends with 3" in error or "ends with 0" in error), True)

damaged = sealed[:-1] + bytes([sealed[-1] ^ 1])
status, output, error = vintage("-d", "-i", keys, given=damaged)
check("damaged at the end, to a pipe", (status, output, "Throw it away" in error), (3, content[:3 * PIECE], True))
check("damaged at the end, to a file", vintage("-d", "-i", keys, "-o", out, given=damaged)[:2], (1, b""))
check("damaged at the end, to a file: the old one stays", out.read_bytes(), b"old")


def no_more_than(size):
    return lambda: (signal.signal(signal.SIGXFSZ, signal.SIG_IGN), resource.setrlimit(resource.RLIMIT_FSIZE, (size, size)))


for arguments in (["-d", "-i", keys, "-o", out, file], ["-r", recipient, "-o", out, plain]):
    status, _, error = vintage(*arguments, preexec_fn=no_more_than(PIECE))
    check(f"no space, {arguments[0]}", (status, "File too large" in error, out.read_bytes()), (1, True, b"old"))
leaves_nothing("outputs")

# ---- Interrupted

for number in signal.SIGINT, signal.SIGTERM, signal.SIGHUP:
    for output in "out", "new":
        process = subprocess.Popen([PROGRAM, "-d", "-i", keys, "-o", output], stdin=subprocess.PIPE, stderr=subprocess.PIPE, env=ENVIRONMENT, cwd=WORK)
        process.stdin.write(sealed[:2 * PIECE])
        process.stdin.flush()
        while not any(path.name.startswith(".vintage-") for path in WORK.iterdir()):
            time.sleep(0.01)
        # The system takes a process from its user if it may leave no core file. Then no other program of theirs can read it.
        owners = [os.stat(f"/proc/{number_of}/mem").st_uid for number_of in (os.getpid(), process.pid)]
        check("a core file and other programs don't get the memory", owners, [os.getuid(), 0])
        process.send_signal(number)
        error = process.communicate()[1].decode()
        check(f"signal {number}, {output}", (process.returncode, "interrupted" in error, out.read_bytes()), (1, True, b"old"))
        leaves_nothing(f"signal {number}, {output}")

# ---- A large file in little memory

LARGE = 1 << 30
options = {"env": ENVIRONMENT, "cwd": WORK, "stdout": subprocess.PIPE}
for form in ([], ["--armor"]):
    zeros = subprocess.Popen(["head", "-c", str(LARGE), "/dev/zero"], stdout=subprocess.PIPE)
    writer = subprocess.Popen([PROGRAM, *form, "-r", recipient], stdin=zeros.stdout, **options)
    reader = subprocess.Popen([PROGRAM, "-d", "-i", keys], stdin=writer.stdout, **options)
    count, is_zero, peaks = 0, True, []
    while part := reader.stdout.read(1 << 20):
        count, is_zero = count + len(part), is_zero and part.count(0) == len(part)
        if count == LARGE >> 1:
            peaks = [int(Path(f"/proc/{process.pid}/status").read_text().split("VmHWM:")[1].split()[0]) for process in (writer, reader)]
    check(f"1 GiB {form}", (count, is_zero), (LARGE, True))
    check(f"1 GiB {form}: the statuses", (writer.wait(), reader.wait()), (0, 0))
    check(f"1 GiB {form}: less than 8 MiB of memory ({peaks} KiB)", len(peaks) == 2 and max(peaks) < 8 << 10)
report("program")
