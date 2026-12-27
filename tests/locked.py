"""An age identity file can itself have a passphrase. Only use a complete list."""
import re

from kit import AGE, PROGRAM, SCRIPT, WORK, at_terminal, check, new_key, report, vintage, written

key, public = new_key("mine")
second, other = new_key("other")
line = b"paper pear"
data = b"backup\n"
pair = written("pair", key.read_bytes() + second.read_bytes())
cipher = written("backup.age", vintage("-r", other, given=data)[1])
for opts, name in [([], "pair.age"), (["-a"], "pair.asc")]:
    assert at_terminal(AGE, "-p", *opts, "-o", name, pair, typed=[line, line])[0] == 0
    status, out, _, shown = at_terminal(SCRIPT, "-d", "-i", name, cipher, typed=[line], hides=False)
    check("unlock " + name, (status, out, line in shown), (0, data, False))
    result = at_terminal(PROGRAM, "keygen", "-y", name, typed=[line])
    check("list " + name, (result[0], result[1].decode().splitlines()), (0, [public, other]))
    result = at_terminal(PROGRAM, "-e", "-i", name, cipher, typed=[line])
    for owner in key, second:
        check("encrypt " + name, vintage("-d", "-i", owner, given=result[1])[:2], (0, cipher.read_bytes()))

armored = (WORK / "pair.asc").read_bytes()
spaced = written("spaced.asc", b"\x0b\x0c \t\r\n" + armored)
result = at_terminal(PROGRAM, "keygen", "-y", spaced, typed=[line])
check("blank line before armor", (result[0], result[1].decode().splitlines()), (0, [public, other]))
status, output, error = vintage("keygen", "-y", "-", given=b"\n" * 1025 + armored)
check("armor preamble limit", (status, output, "breaks the format" in error), (1, b"", True))

out = written("old", b"keep")
for opts, word, hint in [([], b"incorrect", "wrong"), (["--max-work-factor", "1"], line, "work-factor")]:
    result = at_terminal(PROGRAM, "-d", *opts, "-i", "pair.age", "-o", out, cipher, typed=[word])
    check(hint + " stays private", word not in result[3] + result[2].encode() + result[1])
    check(hint, (result[0], result[1], hint in result[2], out.read_bytes()), (1, b"", True, b"keep"))
check("no terminal", vintage("-d", "-i", "pair.age", cipher)[:2], (1, b""))
check("no recursion", vintage("-d", "-i", cipher, cipher)[:2], (1, b""))
long = written("long", key.read_bytes() + b"#" * 70000 + b"\n" + second.read_bytes())
assert at_terminal(PROGRAM, "-p", "-o", "long.age", long, typed=[line, line])[0] == 0
out.write_bytes(b"keep")
cut = written("cut", (WORK/"long.age").read_bytes()[:-1])
result = at_terminal(PROGRAM, "-e", "-i", cut, "-o", out, cipher, typed=[line])
check("no partial list", (result[0], result[1], out.read_bytes()), (1, b"", b"keep"))
locked = (WORK / "pair.age").read_bytes()
after_header = locked.index(b"\n", locked.index(b"\n--- ") + 1) + 1
for count in (0, 15, 16, 31):
    status, output, error = vintage("keygen", "-y", "-", given=locked[:after_header + count])
    check(f"cut before the prompt with {count} bytes after the header", (status, output, "was cut" in error), (1, b"", True))
check("pipe without terminal", vintage("-d", "-i", "-", cipher, given=locked)[:2], (1, b""))
result = at_terminal(PROGRAM, "-d", "-i", "-", cipher, typed=[line], early_input=locked)
check("pipe before prompt", (result[0], result[1], line in result[3]), (0, data, False))
result = at_terminal(PROGRAM, "keygen", "-y", "long.age", typed=[line])
check("whole list", (result[0], result[1].decode().splitlines()), (0, [public, other]))

# A declared cost above the default must stop before expensive work.
costly, edits = re.subn(rb"(-> scrypt [^ ]+ )\d+\n", rb"\g<1>21\n", locked, count=1)
assert edits == 1
written("costly", costly)
for args in [["keygen", "-y", "costly"], ["-e", "-i", "costly", cipher], ["-d", "-i", "costly", cipher]]:
    result = at_terminal(PROGRAM, *args, typed=[line])
    check("cost " + args[0], (result[0], result[1], "21" in result[2], "add " in result[2]), (1, b"", True, args[0] == "-d"))

# A late syntax error gives a line number, never the contents of the line.
bad = written("bad", key.read_bytes() + b"private marker\n")
assert at_terminal(PROGRAM, "-p", "-o", "bad.age", bad, typed=[line, line])[0] == 0
answer = at_terminal(PROGRAM, "keygen", "-y", "bad.age", typed=[line])
visible = answer[1] + answer[2].encode() + answer[3]
check("no partial key output", (answer[0], answer[1]), (1, b""))
check("no private text", not any(word in visible for word in (line, b"private marker", b"AGE-SECRET-KEY")))
report("locked identities")
