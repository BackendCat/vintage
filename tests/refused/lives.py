"""Faults that show only over time. `python3 tests/refused/lives.py NUMBER FOLDER` plants one in a copy of this repository. The program built from it has to
fail tests/lives.py. All are in the part that writes files, where no proof looks."""

import sys
from pathlib import Path

NAME = "programs/vintage_cli/src/output.rs"
FAULTS = [
    # What was written until an interruption gets the name.
    ("        let named = done.and_then(|()| {\n", "        let named = done.or(Ok(())).and_then(|()| {\n"),
    # A file of keys replaces one that appeared since the program looked.
    ("hide(path.to_path_buf(), None, FOR_OWNER, Naming::Keys, stop)?", "hide(path.to_path_buf(), None, FOR_OWNER, Naming::Replace, stop)?"),
    # What goes beyond the limit for the size of files is left out, and nothing says so.
    ("                hidden.left = left_after(hidden.left, bytes).map_err(|error| at(&hidden.path, &error))?;\n",
     "                let Ok(left) = left_after(hidden.left, bytes) else { return Ok(()) };\n                hidden.left = left;\n"),
    # A file has a hidden name from the beginning, as up to 0.3.0.
    ("    let unnamed = new_unnamed(&folder, mode);\n", "    let unnamed = new_unnamed(&folder.join(\"nowhere\"), mode);\n"),
    # All hidden files have the same name. It shows where the file system has no files without one.
    ('format!(".vintage-{digits}")', 'format!(".vintage-{}", digits.len())'),
]

if __name__ == "__main__":
    number, folder = int(sys.argv[1]), Path(sys.argv[2])
    right, wrong = FAULTS[number]
    source = (folder / NAME).read_text()
    assert source.count(right) == 1, f"fault {number} fits {source.count(right)} times"
    (folder / NAME).write_text(source.replace(right, wrong))
