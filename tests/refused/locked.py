"""Plant a fault in a disposable checkout. Its build must fail tests/locked.py.

    python3 tests/refused/locked.py NUMBER FOLDER    # NUMBER from 0 to 5
"""
from pathlib import Path
import sys

FAULTS = [
    ('src/key_files.rs', '-----BEGIN AGE ENCRYPTED FILE-----', '-----BEGIN AGE TEXT-----'),
    ('src/main.rt', 'named(path), Some(from.most_work)', 'named(path), None'),
    ('src/main.rt', 'identities(call.input.as_deref(), None)', 'identities(call.input.as_deref(), Some(1))'),
    ('src/main.rt', 'named(path), None)?.iter', 'named(path), Some(1))?.iter'),
    ('src/key_files.rs', 'lines(&opened, path, identity)', 'lines(&bytes, path, identity)'),
    ('src/key_files.rs', 'else if text.starts_with(b"age-encryption.org/")', 'else if path.is_some() && text.starts_with(b"age-encryption.org/")'),
]

if __name__ == "__main__":
    file, old, new = FAULTS[int(sys.argv[1])]
    source = Path(sys.argv[2]) / "programs/vintage_cli" / file
    text = source.read_text()
    assert text.count(old) == 1
    source.write_text(text.replace(old, new))
