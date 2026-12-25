//! Encrypts and decrypts files, and makes the keys for that.

mod arguments;
mod asking;
mod failure;
mod input;
mod key_files;
mod output;
mod words;

use arguments::{Call, From, Request, To, USAGE, request};
use asking::{new_passphrase, passphrase};
use failure::{Failure, note, refused, wrong_call};
use header::Stanza;
use input::{Input, Stop};
use key_files::{identities, public_text, recipient, recipients, secret_text, secrets};
use output::{Output, write_new};
use randomness::random_key;
use std::env;
use std::io::{self, IsTerminal};
use std::os::linux;
use std::path::PathBuf;
use std::process::ExitCode;
use std::time::SystemTime;
use vintage::{CannotEncrypt, Identity, LONGEST_HEADER, Opener, Recipients, Refused, Sealer, Secret};
use words::in_words;

/// Linux's number for the setting that says whether a crash of this process may leave a file of its memory.
const SET_DUMPABLE: u32 = 4;
/// What age takes for a new file. About a second and 256 MiB.
const NEW_WORK: u8 = 18;
const VERSION: &str = "0.1.0";
const QUIET: &str = "SILENCE_I_KNOW_ITS_NOT_SAFE";

fn main() -> ExitCode {
    // Before a secret is in memory. It also keeps the user's other programs from reading that.
    if linux::prctl_set_dumpable(SET_DUMPABLE, 0) != 0 {
        note("the system does not let this program protect its memory");
        return ExitCode::from(failure::REFUSED);
    }
    let done = match request(env::args_os().skip(1)) {
        Ok(Request::Help) => print(&format!("{USAGE}\n")),
        Ok(Request::Version) => print(&format!("v{}\n", VERSION)),
        Ok(Request::Encrypt(call, to)) => encrypt(&call, &to),
        Ok(Request::Decrypt(call, from)) => decrypt(&call, &from),
        Ok(Request::NewKey { output }) => new_key(output),
        Ok(Request::PublicKeys(call)) => public_keys(&call),
        Err(message) => Err(wrong_call(format!("{message}. `vintage --help` says more"))),
    };
    match done {
        Ok(()) => ExitCode::SUCCESS,
        Err(failure) => {
            note(&failure.message);
            ExitCode::from(failure.status)
        }
    }
}

fn encrypt(call: &Call, to: &To) -> Result<(), Failure> {
    if call.output.is_none() && !to.is_text && io::stdout().is_terminal() {
        return Err(wrong_call("this would fill the terminal with signs that nobody can read. Take `-o`, `--armor` or a pipe"));
    }
    let mut input = opened(call)?;
    let (recipients, names) = if to.has_passphrase {
        (Recipients::Passphrase { passphrase: new_passphrase()?, work: NEW_WORK }, Vec::new())
    } else {
        let (keys, names) = keys(to)?;
        warn_of_quantum_computers();
        (Recipients::Keys(keys), names)
    };
    let (sealer, start) = Sealer::new(&recipients).map_err(|why| match why {
        CannotEncrypt::NoRandomness => refused("the system gives no random bytes"),
        CannotEncrypt::WeakKey(index) => {
            let name = names.get(index).map_or("a recipient", String::as_str);
            refused(format!("{name}: everybody could read what is encrypted to this key"))
        }
        CannotEncrypt::TooMany => refused("there are too many recipients for one file"),
        CannotEncrypt::NobodyToOpenIt | CannotEncrypt::Work => refused("nobody could open the file"),
    })?;

    let mut stop = Stop::new();
    let mut output = Output::open(call.output.as_deref(), &mut stop)?;
    let done = seal(sealer, &start, to.is_text, &mut input, &mut output, &stop);
    output.close(done)
}

fn seal(mut sealer: Sealer, start: &[u8], is_text: bool, input: &mut Input, output: &mut Output, stop: &Stop) -> Result<(), Failure> {
    let mut armor = None;
    if is_text {
        let (writer, line) = armor::Writer::new();
        output.write(&line)?;
        armor = Some(writer);
    }
    let mut sealed = start.to_vec();
    loop {
        if let Some(writer) = armor.take() {
            let (writer, text) = writer.push(&sealed);
            armor = Some(writer);
            sealed = text;
        }
        output.write(&sealed)?;
        let part = input.read(stop)?;
        if part.is_empty() {
            break;
        }
        (sealer, sealed) = sealer.push(&part);
    }
    let last = sealer.finish();
    match armor {
        Some(writer) => {
            let (writer, text) = writer.push(&last);
            output.write(&text)?;
            output.write(&writer.finish())
        }
        None => output.write(&last),
    }
}

/// The public keys that a file is encrypted to, and where each comes from.
fn keys(to: &To) -> Result<(Vec<[u8; 32]>, Vec<String>), Failure> {
    let mut keys = Vec::new();
    for text in &to.recipients {
        let shown = failure::clean(&String::from_utf8_lossy(text));
        keys.push(recipient(text).map_err(|why| wrong_call(format!("{shown}: {why}")))?);
    }
    for path in &to.recipient_files {
        keys.extend(recipients(path)?);
    }
    for path in &to.identity_files {
        keys.extend(secrets(key_files::named(path))?.iter().map(Secret::public));
    }
    let names = keys.iter().map(public_text).collect();
    Ok((keys, names))
}

fn decrypt(call: &Call, from: &From) -> Result<(), Failure> {
    let mut source = Source { input: opened(call)?, armor: None, has_begun: false };
    let mut stop = Stop::new();

    // The first lines say whether to ask for a passphrase.
    let mut held = Vec::new();
    let stanzas = loop {
        let part = source.read(&stop)?;
        held.extend_from_slice(&part);
        match header::read(&held) {
            Ok((header, _)) => break header.stanzas,
            Err(header::Fault::Cut) if !part.is_empty() && held.len() <= LONGEST_HEADER => {}
            Err(_) => break Vec::new(),
        }
    };
    let has_passphrase = matches!(stanzas.as_slice(), [only] if is_kind(only, b"scrypt"));
    let identities = if has_passphrase {
        if !from.identity_files.is_empty() {
            return Err(wrong_call("this file is encrypted with a passphrase, so leave `-i` out"));
        }
        vec![Identity::Passphrase(passphrase()?)]
    } else if stanzas.iter().any(|stanza| is_kind(stanza, b"X25519")) && from.identity_files.is_empty() {
        return Err(wrong_call("this file is encrypted to keys. Name the file with your secret key: `-i PATH`"));
    } else {
        identities(&from.identity_files)?
    };
    let words = |why: Refused| {
        let others = other_kinds(&stanzas);
        refused(match why {
            Refused::NotForUs if identities.is_empty() => format!("this program can't open it. {others}"),
            Refused::NotForUs if !has_passphrase && !others.is_empty() => format!("{}. {others}", in_words(why, false)),
            _ => in_words(why, has_passphrase),
        })
    };

    let (mut opener, first) = Opener::new(&identities, from.most_work).push(&held).map_err(words)?;
    let mut output = match Output::open(call.output.as_deref(), &mut stop) {
        Ok(output) => output,
        Err(failure) => {
            opener.abandon();
            return Err(failure);
        }
    };
    if stanzas.iter().any(|stanza| is_kind(stanza, b"X25519")) {
        warn_of_quantum_computers();
    }
    let mut bytes = first.bytes;
    let done = loop {
        let next = output.write(&bytes).and_then(|()| source.read(&stop));
        let part = match next {
            Ok(part) => part,
            Err(failure) => {
                opener.abandon();
                break Err(failure);
            }
        };
        if part.is_empty() {
            break opener.finish().map_err(words).and_then(|last| output.write(&last));
        }
        match opener.push(&part) {
            Ok((next, more)) => {
                opener = next;
                bytes = more.bytes;
            }
            Err(why) => break Err(words(why)),
        }
    };
    output.close(done)
}

/// The bytes of an encrypted file, also if that is written as text.
struct Source {
    input: Input,
    armor: Option<armor::Reader>,
    has_begun: bool,
}

impl Source {
    /// The next bytes, and none only at the end.
    fn read(&mut self, stop: &Stop) -> Result<Vec<u8>, Failure> {
        loop {
            let part = self.input.read(stop)?;
            if !self.has_begun && !part.is_empty() {
                self.has_begun = true;
                // No file that isn't text begins like this.
                if part[0] == b'-' || part[0].is_ascii_whitespace() {
                    self.armor = Some(armor::Reader::new());
                }
            }
            let Some(reader) = self.armor.take() else { return Ok(part) };
            if part.is_empty() {
                return reader.finish().map(|()| part).map_err(of_armor);
            }
            let (reader, bytes) = reader.push(&part).map_err(of_armor)?;
            self.armor = Some(reader);
            if !bytes.is_empty() {
                return Ok(bytes);
            }
        }
    }
}

fn of_armor(fault: armor::Fault) -> Failure {
    refused(match fault {
        armor::Fault::Cut => "the end is missing: the text was cut",
        armor::Fault::Broken => "the text around the file breaks the format: it was damaged, or this is not a file in the format of age",
    })
}

fn is_kind(stanza: &Stanza, kind: &[u8]) -> bool {
    stanza.arguments.first().is_some_and(|name| name == kind)
}

/// What else could open the file, if this program can't.
fn other_kinds(stanzas: &[Stanza]) -> String {
    let mut kinds: Vec<String> = Vec::new();
    for stanza in stanzas {
        let Some(name) = stanza.arguments.first() else { continue };
        let name = failure::clean(&String::from_utf8_lossy(name));
        if name != "X25519" && !kinds.contains(&name) {
            kinds.push(name);
        }
    }
    if kinds.is_empty() {
        return String::new();
    }
    format!("It is encrypted in ways that this program doesn't have, and age or a plugin of it may: {}", kinds.join(", "))
}

/// With the same words as age, and silent if age is told to be.
fn warn_of_quantum_computers() {
    if env::var_os("AGE_PQC_WARNINGS").is_none_or(|value| value != QUIET) {
        note("warning: the encrypted file could be decrypted by a future quantum computer, see https://age-encryption.org/pq-warning");
    }
}

fn new_key(output: Option<PathBuf>) -> Result<(), Failure> {
    let secret = random_key().map_err(|_| refused("the system gives no random bytes"))?;
    let public = public_text(&Secret::new(secret).public());
    let now = SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).map_err(|_| refused("the clock is before 1970"))?;
    let text = format!("# created: {}\n# public key: {public}\n{}\n", date(now.as_secs()), secret_text(&secret));
    let shows_all = output.is_none() && io::stdout().is_terminal();
    match output {
        Some(path) => write_new(&path, text.as_bytes())?,
        None => print(&text)?,
    }
    if !shows_all {
        eprintln!("Public key: {public}");
    }
    Ok(())
}

fn public_keys(call: &Call) -> Result<(), Failure> {
    let secrets = secrets(call.input.as_deref())?;
    let text: String = secrets.iter().map(|secret| format!("{}\n", public_text(&secret.public()))).collect();
    let mut stop = Stop::new();
    let mut output = Output::open(call.output.as_deref(), &mut stop)?;
    let done = output.write(text.as_bytes());
    output.close(done)
}

fn opened(call: &Call) -> Result<Input, Failure> {
    let input = Input::open(call.input.as_deref())?;
    if call.output.as_ref().is_some_and(|output| input.is_same_as(output)) {
        return Err(wrong_call("the input and the output are the same file"));
    }
    Ok(input)
}

fn print(text: &str) -> Result<(), Failure> {
    let mut stop = Stop::new();
    Output::open(None, &mut stop)?.write(text.as_bytes())
}

/// Seconds since 1970 as RFC 3339 writes them, in UTC.
fn date(seconds: u64) -> String {
    const DAY: u64 = 24 * 60 * 60;
    let (mut days, time) = (seconds / DAY, seconds % DAY);
    let is_leap = |year: u64| (year % 4 == 0 && year % 100 != 0) || year % 400 == 0;
    let mut year = 1970;
    while days >= if is_leap(year) { 366 } else { 365 } {
        days -= if is_leap(year) { 366 } else { 365 };
        year += 1;
    }
    let mut month = 1;
    for length in [31, if is_leap(year) { 29 } else { 28 }, 31, 30, 31, 30, 31, 31, 30, 31, 30] {
        if days < length {
            break;
        }
        days -= length;
        month += 1;
    }
    format!("{year:04}-{month:02}-{:02}T{:02}:{:02}:{:02}Z", days + 1, time / 3600, time / 60 % 60, time % 60)
}
