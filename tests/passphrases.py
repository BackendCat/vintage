"""Passphrases, which are typed at a terminal."""

import shutil

from kit import ENVIRONMENT, PROGRAM, SCRIPT, WORK, at_terminal, check, report, set_echo, vintage
from samples import content, expects, keys, leaves_nothing, plain

# The preliminary check succeeds, but then the settings cannot be saved.
unreadable = 'stty() { if [ "$1" = -g ] && [ -p /dev/stdout ]; then return 1; fi; command stty "$@"; }; . "$0"'
status, output, error, _ = at_terminal("sh", "-c", unreadable, SCRIPT, "--version", hides=False)
check("a terminal whose settings cannot be saved", (status, output, "cannot save" in error), (1, b"", True))

unrestored = 'stty() { case "$1" in -g|-echo) command stty "$@" ;; *) return 1 ;; esac; }; . "$0"'
status, output, error, _ = at_terminal("sh", "-c", unrestored, SCRIPT, "--version", hides=False)
check("a restore warning keeps the program status", (status, bool(output), "cannot restore" in error), (0, True, True))

expects("word.age")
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

# A full line can hide two different endings. Check both prompts.
short = b"x" * 4094
full = short + b"x"
for typed in ([full, full], [full + b"a", full + b"b"], [short, full]):
    status, _, error, _ = at_terminal(PROGRAM, "-p", "-o", "never.age", plain, typed=typed)
    check(f"terminal limit: {list(map(len, typed))}", (status, "4094 bytes" in error), (1, True))
expects("long.age")
status, _, _, _ = at_terminal(PROGRAM, "-p", "-o", "long.age", plain, typed=[short, short])
check("just below the terminal limit", status, 0)
status, output, _, _ = at_terminal(PROGRAM, "-d", "long.age", typed=[short])
check("open with 4094 bytes", (status, output == content), (0, True))

# ---- The terminal shows what is typed after all

status, _, error, _ = at_terminal(PROGRAM, "-p", "-o", "never.age", plain, typed=[b"word", b"word"], before_typing=lambda terminal: set_echo(terminal, True))
check("the terminal began to show it", (status, "take another passphrase" in error), (1, True))
# Wait for the lock refusal before answering. Otherwise one script can finish before the other starts.
command = f'"{SCRIPT}" -d word.age | "{SCRIPT}" -p -o never.age'
status, _, error, shown = at_terminal("bash", "-c", command, typed=[b"word", b"other"], hides=False, wait_for_stderr=True)
check("two scripts in a pipe", (status != 0, "another one runs at this terminal" in error, b"word" in shown, b"other" in shown), (True, True, False, False))
status, output, _, _ = at_terminal("sh", "-c", f'"{SCRIPT}" -d word.age > /dev/null; stty -a < /dev/tty', typed=[b"word"], hides=False)
check("the terminal shows again what is typed", (status, b" echo " in output), (0, True))
(WORK / "few").mkdir()
for name in "sh", "stty", "readlink", "dirname", "tr":
    (WORK / "few" / name).symlink_to(shutil.which(name))
everything = ENVIRONMENT["PATH"]
ENVIRONMENT["PATH"] = str(WORK / "few")
status, output, _, shown = at_terminal(shutil.which("sh"), SCRIPT, "-d", "word.age", typed=[b"word"], hides=False)
ENVIRONMENT["PATH"] = everything
check("without `ps` and `flock`", (status, output == content, b"word" in shown), (0, True, False))
expects("few")
leaves_nothing("passphrases")
report("passphrases")
