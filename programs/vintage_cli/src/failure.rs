//! Why it was not done, and how the program ends.

use std::io::{self, Write};
use std::path::Path;

pub const REFUSED: u8 = 1;
pub const WRONG_CALL: u8 = 2;
pub const NOT_WHOLE: u8 = 3;
pub const NOT_SYNCED: u8 = 4;

const SECRETS: [&str; 2] = ["AGE-SECRET-KEY-", "AGE-PLUGIN-"];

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

/// A text by somebody else, for a message. A message can end in a log, so nothing of a secret key gets into one, also if that
/// stands where a name or a public key belongs.
pub fn clean(text: &str) -> String {
    let capitals = text.to_ascii_uppercase();
    let mut end = text.len();
    for start in SECRETS {
        if let Some(at) = capitals.find(start) {
            end = end.min(at.saturating_add(start.len()));
        }
    }
    let shown = text.get(..end).unwrap_or_default().chars();
    let mut clean: String = shown.map(|character| if character.is_control() { '?' } else { character }).collect();
    if end < text.len() {
        clean.push_str("[...]");
    }
    clean
}

/// Enough of a long text to know it by.
pub fn brief(text: &str) -> String {
    let text = clean(text);
    if text.chars().count() <= 32 { text } else { format!("{}[...]", text.chars().take(24).collect::<String>()) }
}

/// For a person, on the standard error. If that can't be written, only the status is left. It says what came of the output, but
/// neither why nor that a hidden file is left over.
pub fn note(text: &str) {
    let _ = writeln!(io::stderr(), "vintage: {text}");
}
