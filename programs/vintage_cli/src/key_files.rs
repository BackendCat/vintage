//! Keys as text, one in each line.

use crate::failure::{Failure, clean, note, refused, shown};
use crate::input::whole;
use std::path::{Path, PathBuf};
use vintage::{Identity, Secret};

const PUBLIC: &[u8] = b"age";
const SECRET: &[u8] = b"age-secret-key-";
const MOST_BYTES: usize = 16 * 1024 * 1024;
const OTHERS_READ: u32 = 0o044;

pub fn public_text(key: &[u8; 32]) -> String {
    String::from_utf8_lossy(&keys::text(PUBLIC, key)).into_owned()
}

pub fn secret_text(key: &[u8; 32]) -> String {
    String::from_utf8_lossy(&keys::secret_text(SECRET, key)).into_owned()
}

pub fn recipient(text: &[u8]) -> Result<[u8; 32], String> {
    if let Some(key) = keys::read(PUBLIC, text).and_then(|key| key.try_into().ok()) {
        return Ok(key);
    }
    let text = String::from_utf8_lossy(text);
    Err(if text.starts_with("AGE-SECRET-KEY-") {
        "this is a secret key, and only the public one belongs here. If others saw it, it is no secret any more".to_string()
    } else if text.starts_with("ssh-") {
        "this program doesn't encrypt to SSH keys, but age does".to_string()
    } else if text.starts_with("age1") && text.len() != 62 {
        "this is no X25519 key. It may be for a plugin of age, or cut".to_string()
    } else {
        "this is no public key, or there is a typing error in it".to_string()
    })
}

fn secret(text: &[u8]) -> Result<[u8; 32], String> {
    if let Some(key) = keys::read_secret(SECRET, text).and_then(|key| key.try_into().ok()) {
        return Ok(key);
    }
    let text = String::from_utf8_lossy(text);
    Err(if text.starts_with("-----BEGIN AGE") || text.starts_with("age-encryption.org/") {
        "this file of keys is encrypted. Decrypt it first: `vintage --decrypt` can write to a pipe, and `-i -` reads from one".to_string()
    } else if text.starts_with("-----BEGIN") {
        "this program doesn't read SSH keys, but age does".to_string()
    } else if text.starts_with("AGE-PLUGIN-") {
        "this key is for a plugin of age, and this program has none".to_string()
    } else if text.starts_with("age1") {
        "this is a public key, and a secret one is needed".to_string()
    } else {
        "this is no secret key, or there is a typing error in it".to_string()
    })
}

/// The keys of a file of public ones.
pub fn recipients(path: &Path) -> Result<Vec<[u8; 32]>, Failure> {
    let path = named(path);
    let (text, _) = whole(path, MOST_BYTES)?;
    lines(&text, path, recipient)
}

/// The keys of a file of secret ones. `None` is the standard input.
pub fn secrets(path: Option<&Path>) -> Result<Vec<Secret>, Failure> {
    let (text, file) = whole(path, MOST_BYTES)?;
    if let (Some(path), Some(mode)) = (path, file.mode()) && mode & OTHERS_READ != 0 {
        note(&format!("warning: others on this computer may read {}. `chmod 600` keeps them out", shown(path)));
    }
    Ok(lines(&text, path, secret)?.into_iter().map(Secret::new).collect())
}

pub fn identities(paths: &[PathBuf]) -> Result<Vec<Identity>, Failure> {
    let mut identities = Vec::new();
    for path in paths {
        identities.extend(secrets(named(path))?.into_iter().map(Identity::X25519));
    }
    Ok(identities)
}

pub fn named(path: &Path) -> Option<&Path> {
    if path == Path::new("-") { None } else { Some(path) }
}

fn lines(text: &[u8], path: Option<&Path>, read: impl Fn(&[u8]) -> Result<[u8; 32], String>) -> Result<Vec<[u8; 32]>, Failure> {
    let name = path.map_or("the standard input".to_string(), shown);
    let mut keys = Vec::new();
    for (index, line) in text.split(|&byte| byte == b'\n').enumerate() {
        let line = line.strip_suffix(b"\r").unwrap_or(line);
        if line.is_empty() || line[0] == b'#' {
            continue;
        }
        let number = index.saturating_add(1);
        keys.push(read(line).map_err(|why| refused(format!("{name}, line {number}: {}", clean(&why))))?);
    }
    if keys.is_empty() {
        return Err(refused(format!("{name}: there is no key in it")));
    }
    Ok(keys)
}
