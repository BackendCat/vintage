//! Passphrases, which are typed at the terminal.

use crate::failure::{Failure, refused};
use std::fs::{File, OpenOptions};
use std::io::{Read, Write};
use std::os::fd::AsRawFd;
use std::os::linux;

/// The bytes of a `struct termios`, the place of its local flags in there, and the flag that shows what is typed.
const SETTINGS_BYTES: usize = 36;
const LOCAL_FLAGS: usize = 12;
const ECHO: u8 = 8;
const TCGETS: u32 = 0x5401;
/// Keep the original read limit for opening existing files.
const MOST_BYTES: usize = 4096;

/// Of a file that is there already.
pub fn passphrase() -> Result<Vec<u8>, Failure> {
    line(&mut terminal()?, "passphrase: ")
}

pub fn for_keys(name: &str) -> Result<Vec<u8>, Failure> {
    line(&mut terminal()?, &format!("passphrase for keys in {name}: "))
}

/// For a new file. A typing error would lock it for good, so it is asked for twice.
pub fn new_passphrase() -> Result<Vec<u8>, Failure> {
    let mut terminal = terminal()?;
    let passphrase = new_line(&mut terminal, "new passphrase: ")?;
    if passphrase.is_empty() {
        return Err(refused("the passphrase is empty"));
    }
    if new_line(&mut terminal, "the same again: ")? != passphrase {
        return Err(refused("these two are not the same"));
    }
    Ok(passphrase)
}

/// A Linux terminal in canonical mode drops bytes after the first 4095.
/// A full line and the prefix of a longer line look the same.
fn new_line(terminal: &mut File, prompt: &str) -> Result<Vec<u8>, Failure> {
    let value = line(terminal, prompt)?;
    if value.len() >= 4095 {
        return Err(refused("the terminal may have cut the line short. Choose a passphrase of at most 4094 bytes"));
    }
    Ok(value)
}

/// The terminal, if it hides what is typed. The standard library can see that, but not change it.
fn terminal() -> Result<File, Failure> {
    let terminal = OpenOptions::new().read(true).write(true).open("/dev/tty");
    let terminal = terminal.map_err(|error| refused(format!("a passphrase is typed at a terminal, and there is none: {error}")))?;
    if !hides(&terminal) {
        return Err(refused("the terminal would show the passphrase. Run `vintage.sh`, which hides it, with the same options"));
    }
    Ok(terminal)
}

fn hides(terminal: &File) -> bool {
    let mut settings = [0; SETTINGS_BYTES];
    let file = terminal.as_raw_fd();
    file >= 0
        && linux::ioctl_tcgets(file.cast_unsigned(), TCGETS, &mut settings) == 0
        && settings[LOCAL_FLAGS] & ECHO == 0
}

fn line(terminal: &mut File, prompt: &str) -> Result<Vec<u8>, Failure> {
    let failed = |error| refused(format!("the passphrase can't be read: {error}"));
    write!(terminal, "{prompt}").map_err(failed)?;
    let mut line = Vec::new();
    let mut byte = [0];
    loop {
        if terminal.read(&mut byte).map_err(failed)? == 0 {
            return Err(refused("no passphrase was typed"));
        }
        if byte == *b"\n" || line.len() == MOST_BYTES {
            break;
        }
        line.extend_from_slice(&byte);
    }
    // It only ends the line of the prompt.
    let _ = writeln!(terminal);
    // Another program can have changed it meanwhile, such as a second `vintage.sh` that ended.
    if !hides(terminal) {
        return Err(refused("the terminal has shown what was typed, so take another passphrase. Run one `vintage.sh` at a time"));
    }
    Ok(line)
}
