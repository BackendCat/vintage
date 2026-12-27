//! Where the bytes go.
//!
//! A file is written without a name, and gets one only when it is whole and on the disk. So until then what was there stays,
//! and if the program is killed, the system throws the parts away. A file system that has no such files gets one under a hidden
//! name in the same folder. Whatever isn't a regular file, such as a pipe, gets each part at once.

use crate::failure::{Failure, NOT_SYNCED, NOT_WHOLE, at, refused, shown};
use crate::input::{Status, Stop, is_same};
use crate::renaming::{MOST_PATH_BYTES, is_unsupported, link_new, new_unnamed, rename_new};
use crate::rights::Rights;
use randomness::random_key;
use std::fs::{self, File, OpenOptions};
use std::io::{self, ErrorKind, Write};
use std::os::linux;
use std::os::unix::fs::OpenOptionsExt;
use std::path::{Path, PathBuf};

/// Less what the user's `umask` takes away.
pub const FOR_ALL: u32 = 0o666;
pub const FOR_OWNER: u32 = 0o600;

pub struct Output {
    place: Place,
    /// Something went out that can't be taken back.
    has_sent: bool,
}

enum Place {
    Standard,
    /// A device or a pipe.
    Stream(File, PathBuf),
    Hidden(Hidden),
}

struct Hidden {
    file: File,
    hidden: PathBuf,
    /// Whether something has the name `hidden`.
    is_named: bool,
    path: PathBuf,
    folder: PathBuf,
    naming: Naming,
    /// How many bytes more a file may get here.
    left: u64,
}

/// What may happen to a file that has the name already.
enum Naming {
    /// It was there when the output was opened, and is replaced.
    Replace,
    /// None was there. One that appeared meanwhile stays, if the file system has a step for that.
    New,
    /// A file of keys, which never replaces anything. Without that step there is none.
    Keys,
}

impl Output {
    /// `mode` is for a file that is new. From here on, `stop` listens if there is a hidden file.
    pub fn open(path: Option<&Path>, checked: Option<Status>, mode: u32, stop: &mut Stop) -> Result<Output, Failure> {
        let place = match path {
            None => Place::Standard,
            Some(path) => place(path, checked, mode, stop)?,
        };
        Ok(Output { place, has_sent: false })
    }

    /// For keys. The file is for its owner alone, and nothing is replaced.
    pub fn create(path: &Path, stop: &mut Stop) -> Result<Output, Failure> {
        require_absent(path)?;
        Ok(Output { place: hide(path.to_path_buf(), None, FOR_OWNER, Naming::Keys, stop)?, has_sent: false })
    }

    pub fn write(&mut self, bytes: &[u8]) -> Result<(), Failure> {
        if bytes.is_empty() {
            return Ok(());
        }
        match &mut self.place {
            Place::Hidden(hidden) => {
                hidden.left = left_after(hidden.left, bytes).map_err(|error| at(&hidden.path, &error))?;
                hidden.file.write_all(bytes).map_err(|error| at(&hidden.path, &error))
            }
            Place::Standard => {
                self.has_sent = true;
                let mut output = io::stdout().lock();
                let written = output.write_all(bytes).and_then(|()| output.flush());
                written.map_err(|error| refused(format!("the output can't be written: {error}")))
            }
            Place::Stream(file, path) => {
                self.has_sent = true;
                file.write_all(bytes).map_err(|error| at(path, &error))
            }
        }
    }

    /// The end of the work: with all that was written, or with nothing if it failed.
    pub fn close(self, done: Result<(), Failure>) -> Result<(), Failure> {
        let Hidden { file, hidden, mut is_named, path, folder, naming, .. } = match self.place {
            Place::Hidden(hidden) => hidden,
            _ => {
                return done.map_err(|failure| {
                    if !self.has_sent {
                        return failure;
                    }
                    let message = format!("{}\nwhat came out, if anything, may not be whole. Throw it away", failure.message);
                    Failure { message, status: NOT_WHOLE }
                });
            }
        };
        let named = done.and_then(|()| {
            file.sync_all().map_err(|error| at(&path, &error))?;
            if is_named {
                return give_name(&hidden, &path, &naming);
            }
            if matches!(naming, Naming::Replace) {
                // Nothing but a file with a name can take the place of another one.
                link_new(&file, &hidden).map_err(|error| at(&path, &error))?;
                is_named = true;
                return give_name(&hidden, &path, &naming);
            }
            link_new(&file, &path).map_err(|error| if error.kind() == ErrorKind::AlreadyExists { is_there(&path) } else { at(&path, &error) })
        });
        match named {
            // Only now is the name on the disk too. The file has one more name than when it was synced.
            Ok(()) => file.sync_all().and_then(|()| File::open(&folder)).and_then(|folder| folder.sync_all()).map_err(|error| {
                let path = shown(&path);
                let message = format!("{path} is written and whole, but may not survive a power cut, since its name can't be synced: {error}");
                Failure { message, status: NOT_SYNCED }
            }),
            Err(failure) if is_named => Err(remove_hidden(&hidden, failure)),
            Err(failure) => Err(failure),
        }
    }
}

fn remove_hidden(hidden: &Path, mut failure: Failure) -> Failure {
    if let Err(error) = fs::remove_file(hidden) {
        failure.message = format!("{}\n{} is left over: {error}", failure.message, shown(hidden));
    }
    failure
}

fn give_name(hidden: &Path, path: &Path, naming: &Naming) -> Result<(), Failure> {
    let failed = |error: io::Error| at(path, &error);
    if matches!(naming, Naming::Replace) {
        return fs::rename(hidden, path).map_err(failed);
    }
    match rename_new(hidden, path) {
        Ok(()) => Ok(()),
        Err(error) if error.kind() == ErrorKind::AlreadyExists => Err(is_there(path)),
        Err(error) if is_unsupported(&error) && matches!(naming, Naming::Keys) => Err(refused(format!(
            "{}: this file system can't make sure that no other file is replaced, so take another folder for keys: {error}",
            shown(path)
        ))),
        Err(error) if is_unsupported(&error) => {
            require_absent(path)?;
            // A file that appears right now is replaced.
            fs::rename(hidden, path).map_err(failed)
        }
        Err(error) => Err(failed(error)),
    }
}

fn require_absent(path: &Path) -> Result<(), Failure> {
    match fs::symlink_metadata(path) {
        Ok(_) => Err(is_there(path)),
        Err(error) if error.kind() == ErrorKind::NotFound => Ok(()),
        Err(error) => Err(at(path, &error)),
    }
}

/// It wasn't when the output was opened, or it is one for keys.
fn is_there(path: &Path) -> Failure {
    refused(format!("{} is there already, and is not replaced", shown(path)))
}

fn place(path: &Path, checked: Option<Status>, mode: u32, stop: &mut Stop) -> Result<Place, Failure> {
    let failed = |error: io::Error| at(path, &error);
    // It fails for a folder, and for a file that is protected.
    let (path, rights) = match OpenOptions::new().write(true).open(path) {
        Ok(file) => {
            // A missing name during the checks never authorizes replacing an existing file.
            let opened = Status::from_metadata(&file.metadata().map_err(failed)?);
            if !is_same(checked, Some(opened)) {
                return Err(refused(format!("{}: the output is not the file checked before writing", shown(path))));
            }
            if !opened.is_file() {
                return Ok(Place::Stream(file, path.to_path_buf()));
            }
            // So that a link stays one, and what it leads to is replaced.
            // Keep a short relative path short. The temporary name must fit in the same folder.
            let real = if fs::symlink_metadata(path).map_err(failed)?.file_type().is_symlink() {
                fs::canonicalize(path).map_err(failed)?
            } else {
                path.to_path_buf()
            };
            (real, Some(Rights::of(&file).map_err(failed)?))
        }
        Err(error) if checked.is_none() && error.kind() == ErrorKind::NotFound => {
            require_absent(path)?;
            (path.to_path_buf(), None)
        }
        Err(error) => return Err(failed(error)),
    };
    let naming = if rights.is_some() { Naming::Replace } else { Naming::New };
    hide(path, rights, mode, naming, stop)
}

/// Makes the file that nobody sees yet. From here on, `stop` listens.
fn hide(path: PathBuf, rights: Option<Rights>, mode: u32, naming: Naming, stop: &mut Stop) -> Result<Place, Failure> {
    if path.file_name().is_none() {
        return Err(refused(format!("{} is not the name of a file", shown(&path))));
    }
    let folder = match path.parent() {
        Some(folder) if !folder.as_os_str().is_empty() => folder.to_path_buf(),
        _ => PathBuf::from("."),
    };
    let secret = random_key().map_err(|_| refused("the system gives no random bytes"))?;
    let digits: String = secret[..16].iter().map(|byte| format!("{byte:02x}")).collect();
    let name = format!(".vintage-{digits}");
    let mut hidden = folder.join(&name);
    // A long spelling of a short folder can leave too little room for the hidden name.
    if hidden.as_os_str().len() >= MOST_PATH_BYTES {
        hidden = fs::canonicalize(&folder).map_err(|error| at(&folder, &error))?.join(name);
    }

    stop.listen()?;
    let mode = if rights.is_some() { FOR_OWNER } else { mode };
    let unnamed = new_unnamed(&folder, mode);
    let is_named = unnamed.is_err();
    let file = unnamed.or_else(|_| OpenOptions::new().write(true).create_new(true).mode(mode).open(&hidden)).map_err(|error| {
        refused(format!("{}: no new file can be made in this folder, and the output is one until it is whole: {error}", shown(&folder)))
    })?;
    if let Some(rights) = rights {
        if let Err(error) = rights.give(&file) {
            let path = shown(&path);
            let failure = refused(format!("{path}: a new file can't get the owner and the rights of this one, so take another name: {error}"));
            return Err(if is_named { remove_hidden(&hidden, failure) } else { failure });
        }
    }
    Ok(Place::Hidden(Hidden { file, hidden, is_named, path, folder, naming, left: most_bytes() }))
}

/// The longest file that the user may write, as `ulimit -f` sets it. The system would end the program for one byte more, and
/// the hidden file would be left over.
fn most_bytes() -> u64 {
    const THIS_PROCESS: u32 = 0;
    const FILE_SIZE: u32 = 1;
    // What counts, and then what it could be raised to.
    let mut limits = [0; 16];
    let answer = linux::prlimit64(THIS_PROCESS, FILE_SIZE, 0, &mut limits);
    let limit = limits.first_chunk::<8>().map(|bytes| u64::from_le_bytes(*bytes));
    if answer == 0 { limit.unwrap_or(u64::MAX) } else { u64::MAX }
}

fn left_after(left: u64, bytes: &[u8]) -> io::Result<u64> {
    const TOO_LARGE: i32 = 27;
    left.checked_sub(bytes.len() as u64).ok_or_else(|| io::Error::from_raw_os_error(TOO_LARGE))
}
