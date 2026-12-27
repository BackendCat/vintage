"""Checks that README.md shows its example as the file has it. A block that stands below a line
`<!-- example: FILE FIRST-LAST -->` has to be these lines of the file. Also check options in the example commands."""

import pathlib
import re
import sys

root = pathlib.Path(__file__).parent.parent
readme = (root / "README.md").read_text()
blocks = re.findall(r"<!-- example: (\S+) (\d+)-(\d+) -->\n```\w*\n(.*?)```\n", readme, re.DOTALL)
if len(blocks) != readme.count("<!-- example:"):
    sys.exit("An example marker has no matching code block")
if len(blocks) != 1:
    sys.exit(f"README.md has {len(blocks)} blocks from files, and 1 is expected")
for name, first, last, shown in blocks:
    lines = (root / name).read_text().splitlines(keepends=True)
    if "".join(lines[int(first) - 1 : int(last)]) != shown:
        sys.exit(f"README.md does not show {name} as it is")

program = root / "programs/vintage_cli/src/arguments.rs"
usage = re.search(r'USAGE: &str = "(.*?)";', program.read_text(), re.DOTALL)[1]

def options(text):
    calls = re.findall(r"(?:^|\$ |\| |`)[ \t]*(?:\./)?vintage(?:\.sh)?[ \t]+([^`|&\n]*)", text, re.MULTILINE)
    return {option for call in calls for option in re.findall(r"(?<![\w-])--?[A-Za-z][A-Za-z-]*", call)}


sample = "$ ./vintage --decrypt\n  echo hello | ./vintage -R list | cmp - file\n`vintage.sh -p`"
if options(sample) != {"--decrypt", "-R", "-p"}:
    sys.exit("failed to read the options in example commands")
named = options(readme)
unknown = sorted(option for option in named if not re.search(rf"(?<![\w-]){re.escape(option)}(?![\w-])", usage))
if unknown:
    sys.exit(f"Unknown options in README.md: {unknown}")
if len(named) < 8:
    sys.exit(f"Expected at least 8 distinct options in README.md, found {sorted(named)}")
print("The README example matches its source and the commands use known options")
