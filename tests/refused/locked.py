"""Plant a fault in a disposable checkout. Its build must fail tests/locked.py.

    python3 tests/refused/locked.py NUMBER FOLDER    # NUMBER from 0 to 4
"""
from pathlib import Path
import sys

FAULTS = [
    ('src/key_files.rs', '-----BEGIN AGE ENCRYPTED FILE-----', '-----BEGIN AGE TEXT-----'),
    ('src/main.rt', 'named(path), from.most_work', 'named(path), arguments::USUAL_WORK'),
    ('src/main.rt', 'identities(call.input.as_deref(), arguments::USUAL_WORK)', 'identities(call.input.as_deref(), 1)'),
    ('src/main.rt', 'named(path), arguments::USUAL_WORK)?.iter', 'named(path), 1)?.iter'),
    ('src/key_files.rs', 'lines(&opened, path, identity)', 'lines(&bytes, path, identity)'),
]

if __name__ == "__main__":
    file, old, new = FAULTS[int(sys.argv[1])]
    source = Path(sys.argv[2]) / "programs/vintage_cli" / file
    text = source.read_text()
    assert text.count(old) == 1
    source.write_text(text.replace(old, new))
