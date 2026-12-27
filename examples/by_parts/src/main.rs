//! Encrypts a text for the owner of a new key, and opens the file again from parts as a network would bring them.

use randomness::random_key;
use std::process::ExitCode;
use vintage::{HybridSecret, Identity, Opener, Recipients, Refused, encrypt};

/// Gives each part of the content to `write` as soon as it was checked. The end of the file can still be missing then, so
/// what was written counts only after `Ok`.
fn open_by_parts<'a>(
    parts: impl Iterator<Item = &'a [u8]> + Drop,
    identities: &[Identity],
    mut write: impl FnMut(&[u8]) + Drop,
) -> Result<(), Refused> {
    let mut opener = Opener::new(identities, 20);
    for part in parts {
        let (next, unfinished) = opener.push(part)?;
        write(&unfinished.bytes);
        opener = next;
    }
    write(&opener.finish()?);
    Ok(())
}

fn main() -> ExitCode {
    let Ok(seed) = random_key() else { return ExitCode::FAILURE };
    let secret = HybridSecret::new(seed);
    let text = "Meet me at the old mill at nine.\n".repeat(5000);
    let Ok(file) = encrypt(text.as_bytes(), &Recipients::Hybrid(vec![secret.public()])) else { return ExitCode::FAILURE };

    let identities = [Identity::Hybrid(secret)];
    let mut content = Vec::new();
    let opened = open_by_parts(file.chunks(1000), &identities, |part| content.extend_from_slice(part));
    println!("{opened:?}, {} bytes, the same: {}", content.len(), content == text.as_bytes());

    let mut beginning = Vec::new();
    let cut = open_by_parts(file[..100_000].chunks(1000), &identities, |part| beginning.extend_from_slice(part));
    println!("{cut:?}, {} bytes, a beginning: {}", beginning.len(), text.as_bytes().starts_with(&beginning));
    if opened.is_err() || content != text.as_bytes() || cut.is_ok() || beginning.is_empty() || !text.as_bytes().starts_with(&beginning) {
        return ExitCode::FAILURE;
    }
    ExitCode::SUCCESS
}
