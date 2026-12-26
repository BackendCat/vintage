"""An age identity file can itself have a passphrase. Only use a complete list."""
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

out = written("old", b"keep")
for opts, word, hint in [([], b"incorrect", "wrong"), (["--max-work-factor", "1"], line, "work-factor")]:
    result = at_terminal(PROGRAM, "-d", *opts, "-i", "pair.age", "-o", out, cipher, typed=[word])
    check(hint, (result[0], result[1], hint in result[2], out.read_bytes()), (1, b"", True, b"keep"))
check("no terminal", vintage("-d", "-i", "pair.age", cipher)[:2], (1, b""))
check("no recursion", vintage("-d", "-i", cipher, cipher)[:2], (1, b""))
long = written("long", key.read_bytes() + b"#" * 70000 + b"\n" + second.read_bytes())
assert at_terminal(PROGRAM, "-p", "-o", "long.age", long, typed=[line, line])[0] == 0
out.write_bytes(b"keep")
cut = written("cut", (WORK/"long.age").read_bytes()[:-1])
result = at_terminal(PROGRAM, "-e", "-i", cut, "-o", out, cipher, typed=[line])
check("no partial list", (result[0], result[1], out.read_bytes()), (1, b"", b"keep"))
report("locked identities")
