//! Why it was not done, and how the program ends.

use std::io::{self, Write};
use std::path::Path;

pub const REFUSED: u8 = 1;
pub const WRONG_CALL: u8 = 2;
pub const NOT_WHOLE: u8 = 3;

pub struct Failure {
    pub message: String,
    pub status: u8,
}

pub fn refused(message: impl Into<String>) -> Failure {
    Failure { message: message.into(), status: REFUSED }
}

pub fn wrong_call(message: impl Into<String>) -> Failure {
    Failure { message: message.into(), status: WRONG_CALL }
}

pub fn at(path: &Path, error: &io::Error) -> Failure {
    refused(format!("{}: {error}", shown(path)))
}

/// A path without anything that could change what the terminal shows.
pub fn shown(path: &Path) -> String {
    clean(&path.to_string_lossy())
}

pub fn clean(text: &str) -> String {
    text.chars().map(|character| if character.is_control() { '?' } else { character }).collect()
}

/// Enough of a long text to know it by.
pub fn brief(text: &str) -> String {
    if text.chars().count() <= 80 { clean(text) } else { format!("{}[...]", clean(&text.chars().take(40).collect::<String>())) }
}

/// For a person, beside the output, which a program may read. Whoever doesn't read it loses nothing that the status says.
pub fn note(text: &str) {
    let _ = writeln!(io::stderr(), "vintage: {text}");
}
