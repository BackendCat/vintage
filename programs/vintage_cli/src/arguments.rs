//! What the program is asked to do. The words and options are those of age and age-keygen.

use std::ffi::OsString;
use std::os::unix::ffi::OsStrExt;
use std::path::PathBuf;
use vintage::HIGHEST_WORK;

pub const USAGE: &str = "\
usage: vintage [--encrypt] (-r RECIPIENT | -R PATH)... [--armor] [-o OUTPUT] [INPUT]
       vintage [--encrypt] --passphrase [--armor] [-o OUTPUT] [INPUT]
       vintage --decrypt [-i PATH]... [--max-work-factor N] [-o OUTPUT] [INPUT]
       vintage keygen [-pq=false] [-o OUTPUT]
       vintage keygen -y [-o OUTPUT] [INPUT]

Encrypts and decrypts files in the format of age (https://age-encryption.org). INPUT is the standard input if it isn't given
or is `-`, and OUTPUT is the standard output. Options stand before INPUT.

  -e, --encrypt               encrypt, also if this isn't said
  -d, --decrypt               decrypt
  -o, --output OUTPUT         write to this file. Its old content stays until the new one is whole
  -a, --armor                 write text that mail and a clipboard leave as it is
  -p, --passphrase            encrypt with a passphrase, which you type twice
  -r, --recipient RECIPIENT   encrypt to this public key, `age1pq1...` or `age1...`. Can be
                              repeated
  -R, --recipients-file PATH  encrypt to the public keys in this file. Can be repeated
  -i, --identity PATH         use the secret keys in this file, optionally locked with a passphrase. Can be repeated.
                              With --encrypt, encrypt to them
      --max-work-factor N     take passphrases that cost up to 2^N rounds of scrypt and 2^N KiB of memory. N is 20 if it isn't
                              said, which is 1 GiB, and 24 at most
      --version               print the version
  -h, --help                  print this
  keygen                      make a new key. An OUTPUT that is there is never replaced, also with -y
  keygen -pq=false            make a key of the old kind, X25519 alone, for programs that don't know the new one
  keygen -y                   print the public keys of the secret ones in INPUT

A key that `keygen` makes is for MLKEM768-X25519, which is meant to hold against a quantum computer too. Its public key has
1959 letters. One file is for keys of the new kind or of the old, and not for both.

A file of keys has one in each line. Empty lines and lines that start with `#` don't count. `-` is the standard input.
No secret is taken as an argument, since other programs can see those. A passphrase is typed at the terminal, which has to
hide it: `vintage.sh` beside this program sees to that. Only one can run at a terminal at a time.

Whoever has your public key can encrypt a file to you, and nothing in the file says who it was.

What comes in is encrypted, whether the program in front of a pipe had finished or not. Look at its status too.

Decrypting to a file, nothing appears under its name until all of it was checked, and a new one is for you alone. To the
standard output, a device or a pipe, each part goes out as soon as it was checked, and the end can still be missing. So look
at the status before you use what came:

ends with 0  it was done
          1  it failed, and nothing came out: OUTPUT is as it was
          2  the call is wrong, and nothing was written
          3  what came out, if anything, may not be whole: throw it away
          4  OUTPUT is written and whole, but its name can't be synced, so it may not survive a power cut

If a signal ended it, for instance because memory ran out, use nothing of what came";

pub const USUAL_WORK: u8 = 20;

pub enum Request {
    Help,
    Version,
    Encrypt(Call, To),
    Decrypt(Call, From),
    NewKey { output: Option<PathBuf>, is_hybrid: bool },
    PublicKeys(Call),
}

/// `None` is the standard input and output.
pub struct Call {
    pub input: Option<PathBuf>,
    pub output: Option<PathBuf>,
}

pub struct To {
    pub is_text: bool,
    pub has_passphrase: bool,
    pub recipients: Vec<Vec<u8>>,
    pub recipient_files: Vec<PathBuf>,
    pub identity_files: Vec<PathBuf>,
}

pub struct From {
    pub identity_files: Vec<PathBuf>,
    pub most_work: u8,
}

#[derive(Default)]
struct Options {
    encrypts: bool,
    decrypts: bool,
    is_text: bool,
    has_passphrase: bool,
    prints_public: bool,
    help: bool,
    version: bool,
    output: Option<PathBuf>,
    recipients: Vec<Vec<u8>>,
    recipient_files: Vec<PathBuf>,
    identity_files: Vec<PathBuf>,
    most_work: Option<u8>,
    is_hybrid: Option<bool>,
}

/// Or what is wrong with the call.
pub fn request(mut arguments: impl Iterator<Item = OsString>) -> Result<Request, String> {
    let mut first = arguments.next();
    let makes_keys = first.as_ref().is_some_and(|word| word.as_bytes() == b"keygen");
    if makes_keys {
        first = arguments.next();
    }
    let mut options = Options::default();
    let mut input = None;
    let mut next = first;
    while let Some(word) = next {
        if word.as_bytes() == b"--" {
            input = arguments.next();
            break;
        }
        if word.as_bytes() == b"-" || word.as_bytes().first() != Some(&b'-') {
            input = Some(word);
            break;
        }
        options.take(word.as_bytes(), &mut arguments)?;
        next = arguments.next();
    }
    if options.help {
        return Ok(Request::Help);
    }
    if options.version {
        return Ok(Request::Version);
    }
    if arguments.next().is_some() {
        return Err("there is more than one input. Options stand before the input".to_string());
    }

    // A lone dash still counts as an input for keygen.
    let input = input.map(PathBuf::from);
    let input = if makes_keys && !options.prints_public { input } else { input.filter(is_named) };
    let call = Call { input, output: options.output.take().filter(is_named) };
    if makes_keys { options.keys(call) } else { options.files(call) }
}

impl Options {
    fn take(&mut self, word: &[u8], rest: &mut impl Iterator<Item = OsString>) -> Result<(), String> {
        let name = word.strip_prefix(b"--").or(word.strip_prefix(b"-")).unwrap_or_default();
        let (name, given) = match name.iter().position(|&byte| byte == b'=') {
            Some(at) => (&name[..at], Some(&name[at + 1..])),
            None => (name, None),
        };
        let shown = crate::failure::brief(&String::from_utf8_lossy(name));
        if name == b"pq" {
            self.is_hybrid = Some(match given {
                None | Some(b"true") => true,
                Some(b"false") => false,
                Some(_) => return Err("`pq` is `true` or `false`".to_string()),
            });
            return Ok(());
        }
        let flag = match name {
            b"e" | b"encrypt" => Some(&mut self.encrypts),
            b"d" | b"decrypt" => Some(&mut self.decrypts),
            b"a" | b"armor" => Some(&mut self.is_text),
            b"p" | b"passphrase" => Some(&mut self.has_passphrase),
            b"y" => Some(&mut self.prints_public),
            b"h" | b"help" => Some(&mut self.help),
            b"version" => Some(&mut self.version),
            _ => None,
        };
        if let Some(flag) = flag {
            if given.is_some() {
                return Err(format!("`{shown}` takes no value"));
            }
            *flag = true;
            return Ok(());
        }
        if !matches!(name, b"o" | b"output" | b"r" | b"recipient" | b"R" | b"recipients-file" | b"i" | b"identity" | b"max-work-factor") {
            return Err(format!("there is no option `{shown}`"));
        }
        let value = match given {
            Some(value) => value.to_vec(),
            None => rest.next().ok_or(format!("`{shown}` needs a value"))?.as_bytes().to_vec(),
        };
        let path = || PathBuf::from(std::ffi::OsStr::from_bytes(&value));
        match name {
            b"o" | b"output" => {
                if self.output.is_some() {
                    return Err("there is more than one output".to_string());
                }
                self.output = Some(path());
            }
            b"r" | b"recipient" => self.recipients.push(value),
            b"R" | b"recipients-file" => self.recipient_files.push(path()),
            b"i" | b"identity" => self.identity_files.push(path()),
            _ => {
                let work = std::str::from_utf8(&value).ok().and_then(|text| text.parse::<u8>().ok());
                match work {
                    Some(work) if work > 0 && work <= HIGHEST_WORK => self.most_work = Some(work),
                    _ => return Err(format!("`{shown}` is a number from 1 to {HIGHEST_WORK}")),
                }
            }
        }
        Ok(())
    }

    fn keys(self, call: Call) -> Result<Request, String> {
        if self.encrypts || self.decrypts || self.is_text || self.has_passphrase || self.has_recipients()
            || !self.identity_files.is_empty() || self.most_work.is_some()
        {
            return Err("`keygen` takes only `-o`, `-y` and `-pq=false`".to_string());
        }
        if self.prints_public {
            if self.is_hybrid.is_some() {
                return Err("`-pq` is for a new key, and `-y` for one that is there".to_string());
            }
            return Ok(Request::PublicKeys(call));
        }
        if call.input.is_some() {
            return Err("`keygen` takes an input only with `-y`".to_string());
        }
        Ok(Request::NewKey { output: call.output, is_hybrid: self.is_hybrid.unwrap_or(true) })
    }

    fn files(self, call: Call) -> Result<Request, String> {
        if self.prints_public || self.is_hybrid.is_some() {
            return Err("`-y` and `-pq` belong to `keygen`".to_string());
        }
        let keys = self.recipient_files.iter().chain(self.identity_files.iter());
        let from_input = keys.filter(|path| !is_named(path)).count();
        if from_input > usize::from(call.input.is_some()) {
            return Err("the standard input would be read for two things. Name the INPUT, or the files with the keys".to_string());
        }
        if self.encrypts && self.decrypts {
            return Err("`--encrypt` and `--decrypt` can't stand together".to_string());
        }
        if self.decrypts {
            if self.is_text {
                return Err("`--armor` is for encrypting. When decrypting, text is noticed by itself".to_string());
            }
            if self.has_passphrase {
                return Err("`--passphrase` is for encrypting. When decrypting, it is asked for if the file needs one".to_string());
            }
            if self.has_recipients() {
                return Err("a file is decrypted with a secret key, `-i PATH`, and not with a recipient".to_string());
            }
            let from = From { identity_files: self.identity_files, most_work: self.most_work.unwrap_or(USUAL_WORK) };
            return Ok(Request::Decrypt(call, from));
        }
        if self.most_work.is_some() {
            return Err("`--max-work-factor` is for decrypting".to_string());
        }
        if !self.identity_files.is_empty() && !self.encrypts {
            return Err("`-i` needs `--decrypt`, or `--encrypt` to encrypt to these keys".to_string());
        }
        let has_keys = self.has_recipients() || !self.identity_files.is_empty();
        if self.has_passphrase && has_keys {
            return Err("a file has a passphrase or recipients, and not both".to_string());
        }
        if !self.has_passphrase && !has_keys {
            return Err("nobody could open the file. Name a recipient with `-r` or `-R`, or take `-p`".to_string());
        }
        let to = To {
            is_text: self.is_text,
            has_passphrase: self.has_passphrase,
            recipients: self.recipients,
            recipient_files: self.recipient_files,
            identity_files: self.identity_files,
        };
        Ok(Request::Encrypt(call, to))
    }

    fn has_recipients(&self) -> bool {
        !self.recipients.is_empty() || !self.recipient_files.is_empty()
    }
}

fn is_named(path: &PathBuf) -> bool {
    path.as_os_str().as_bytes() != b"-"
}
