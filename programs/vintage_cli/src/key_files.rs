//! Keys as text, one in each line.

use crate::failure::{Failure, clean, note, refused, shown};
use crate::input::{Status, whole};
use std::path::Path;
use vintage::{HybridSecret, Identity, Secret};

const PUBLIC: &[u8] = b"age";
const HYBRID_PUBLIC: &[u8] = b"age1pq";
const SECRET: &[u8] = b"age-secret-key-";
const HYBRID_SECRET: &[u8] = b"age-secret-key-pq-";
const MOST_BYTES: usize = 16 * 1024 * 1024;

#[derive(Drop)]
pub enum PublicKey {
    Hybrid([u8; 1216]),
    X25519([u8; 32]),
}

impl PublicKey {
    pub fn text(&self) -> String {
        let text = match self {
            PublicKey::Hybrid(key) => vintage_keys::text(HYBRID_PUBLIC, key),
            PublicKey::X25519(key) => vintage_keys::text(PUBLIC, key),
        };
        String::from_utf8_lossy(&text).into_owned()
    }
}

/// A new secret key as a line of a file, and its public one.
pub fn new_pair(secret: [u8; 32], is_hybrid: bool) -> (String, PublicKey) {
    let (prefix, public) = if is_hybrid {
        (HYBRID_SECRET, PublicKey::Hybrid(HybridSecret::new(secret).public()))
    } else {
        (SECRET, PublicKey::X25519(Secret::new(secret).public()))
    };
    (String::from_utf8_lossy(&vintage_keys::secret_text(prefix, &secret)).into_owned(), public)
}

pub fn recipient(text: &[u8]) -> Result<PublicKey, String> {
    if let Some(key) = vintage_keys::read(HYBRID_PUBLIC, text).and_then(|key| key.try_into().ok()) {
        return Ok(PublicKey::Hybrid(key));
    }
    if let Some(key) = vintage_keys::read(PUBLIC, text).and_then(|key| key.try_into().ok()) {
        return Ok(PublicKey::X25519(key));
    }
    let text = String::from_utf8_lossy(text);
    let is_plugins = |rest: &str| !rest.starts_with("pq1") && rest.contains('1');
    Err(if text.starts_with("AGE-SECRET-KEY-") {
        "this is a secret key, and only the public one belongs here. If others saw it, it is no secret any more".to_string()
    } else if text.starts_with("ssh-") {
        "this program doesn't encrypt to SSH keys, but age does".to_string()
    } else if text.strip_prefix("age1").is_some_and(is_plugins) {
        "this key is for a plugin of age, or of a kind that this program doesn't have".to_string()
    } else {
        "this is no public key, or it was cut, or there is a typing error in it".to_string()
    })
}

fn identity(text: &[u8]) -> Result<Identity, String> {
    if let Some(key) = vintage_keys::read_secret(HYBRID_SECRET, text).and_then(|key| key.try_into().ok()) {
        return Ok(Identity::Hybrid(HybridSecret::new(key)));
    }
    if let Some(key) = vintage_keys::read_secret(SECRET, text).and_then(|key| key.try_into().ok()) {
        return Ok(Identity::X25519(Secret::new(key)));
    }
    let text = String::from_utf8_lossy(text);
    Err(if text.starts_with("-----BEGIN AGE") || text.starts_with("age-encryption.org/") {
        "only one layer of encryption is supported for a file of keys".to_string()
    } else if text.starts_with("-----BEGIN") {
        "this program doesn't read SSH keys, but age does".to_string()
    } else if text.starts_with("AGE-PLUGIN-") {
        "this key is for a plugin of age, and this program has none".to_string()
    } else if text.starts_with("age1") {
        "this is a public key, and a secret one is needed".to_string()
    } else {
        "this is no secret key, or it was cut, or there is a typing error in it".to_string()
    })
}

/// `None` for a passphrase, which has none.
pub fn public_of(identity: &Identity) -> Option<PublicKey> {
    match identity {
        Identity::Hybrid(secret) => Some(PublicKey::Hybrid(secret.public())),
        Identity::X25519(secret) => Some(PublicKey::X25519(secret.public())),
        Identity::Passphrase(_) => None,
    }
}

/// The keys of a file of public ones.
pub fn recipients(path: &Path) -> Result<Vec<PublicKey>, Failure> {
    let path = named(path);
    let (text, _) = whole(path, MOST_BYTES)?;
    lines(&text, path, recipient)
}

/// The keys of a file of secret ones. `None` is the standard input.
pub fn identities(path: Option<&Path>, decryption_limit: Option<u8>) -> Result<Vec<Identity>, Failure> {
    let (text, file) = whole(path, MOST_BYTES)?;
    let readable = file.status().is_some_and(Status::others_read);
    // Locate the marker, but let the armor reader check the entire preamble and its size.
    let start = text.iter().position(|&byte| !matches!(byte, b' ' | b'\t'..=b'\r'));
    let first = start.and_then(|at| text.get(at..));
    let bytes = if first.is_some_and(|rest| rest.starts_with(b"-----BEGIN AGE ENCRYPTED FILE-----")) {
        let (reader, decoded) = armor::Reader::new().push(&text).map_err(crate::of_armor)?;
        reader.finish().map_err(crate::of_armor)?;
        decoded
    } else if text.starts_with(b"age-encryption.org/") {
        text
    } else {
        if let Some(path) = path && readable {
            note(&format!("warning: others on this computer may read {}. `chmod 600` keeps them out", shown(path)));
        }
        return lines(&text, path, identity);
    };
    let name = path.map_or("the standard input".to_string(), shown);
    let (header, rest) = header::read(&bytes).map_err(|_| refused(format!("{name}: broken header on a file of keys")))?;
    if !matches!(header.stanzas.as_slice(), [only] if crate::is_kind(only, b"scrypt")) {
        return Err(refused(format!("{name}: a file of keys must be locked with a passphrase")));
    }
    // The whole file is here. Even an empty list needs a nonce and a final tag.
    if rest.len() < 16 + 16 {
        return Err(refused(format!("{name}: {}", crate::in_words(vintage::Refused::Cut, false))));
    }
    // Do not use any key until the whole list, including its end, has been checked.
    if path.is_some() && readable {
        note(&format!("others on this computer may read the encrypted file {name}. Use chmod 600 to restrict access"));
    }
    let secret = Identity::Passphrase(crate::asking::for_keys(&name)?);
    let limit = decryption_limit.unwrap_or(crate::arguments::USUAL_WORK);
    let opened = vintage::decrypt(&bytes, &[secret], limit).map_err(|why| {
        if decryption_limit.is_none() && let vintage::Refused::TooCostly(work) = why {
            return refused(format!("{name}: work factor {work} exceeds {limit}. Only -d accepts --max-work-factor"));
        }
        refused(format!("{name}: {}", crate::in_words(why, true)))
    })?;
    lines(&opened, path, identity)
}

pub fn named(path: &Path) -> Option<&Path> {
    if path == Path::new("-") { None } else { Some(path) }
}

fn lines<Key: Drop>(text: &[u8], path: Option<&Path>, read: impl Fn(&[u8]) -> Result<Key, String>) -> Result<Vec<Key>, Failure> {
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
