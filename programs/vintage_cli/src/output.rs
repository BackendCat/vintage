//! Where the bytes go.
//!
//! A file is written under a hidden name in the same folder, and gets its own name only when it is whole and on the disk. So
//! until then what was there stays. Whatever isn't a regular file, such as a pipe, gets each part at once.

use crate::failure::{Failure, NOT_WHOLE, at, refused, shown};
use crate::input::Stop;
use crate::renaming::rename_new;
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
    path: PathBuf,
    folder: PathBuf,
    /// Nothing had the name when the work began.
    is_new: bool,
    /// How many bytes more a file may get here.
    left: u64,
}

impl Output {
    /// `mode` is for a file that is new. From here on, `stop` listens if there is a hidden file.
    pub fn open(path: Option<&Path>, mode: u32, stop: &mut Stop) -> Result<Output, Failure> {
        let place = match path {
            None => Place::Standard,
            Some(path) => place(path, mode, stop)?,
        };
        Ok(Output { place, has_sent: false })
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
        let Hidden { file, hidden, path, folder, is_new, .. } = match self.place {
            Place::Hidden(hidden) => hidden,
            _ => {
                return done.map_err(|failure| {
                    if !self.has_sent {
                        return failure;
                    }
                    let message = format!("{}\nwhat came out is not whole. Throw it away", failure.message);
                    Failure { message, status: NOT_WHOLE }
                });
            }
        };
        let named = done.and_then(|()| {
            let rename = || if is_new { rename_new(&hidden, &path) } else { fs::rename(&hidden, &path) };
            file.sync_all().and_then(|()| rename()).map_err(|error| {
                if error.kind() == ErrorKind::AlreadyExists {
                    refused(format!("{} appeared while this program worked, and is not replaced", shown(&path)))
                } else {
                    at(&path, &error)
                }
            })
        });
        match named {
            // The file has its name. A folder that can't be synced loses at most that, and only if the power fails now.
            Ok(()) => {
                let _ = File::open(&folder).and_then(|folder| folder.sync_all());
                Ok(())
            }
            Err(mut failure) => {
                if let Err(error) = fs::remove_file(&hidden) {
                    failure.message = format!("{}\n{} is left over: {error}", failure.message, shown(&hidden));
                }
                Err(failure)
            }
        }
    }
}

fn place(path: &Path, mode: u32, stop: &mut Stop) -> Result<Place, Failure> {
    let failed = |error: io::Error| at(path, &error);
    // It fails for a folder, and for a file that is protected.
    let (path, rights) = match OpenOptions::new().write(true).open(path) {
        Ok(file) => {
            if !file.metadata().map_err(failed)?.is_file() {
                return Ok(Place::Stream(file, path.to_path_buf()));
            }
            // So that a link stays one, and what it leads to is replaced.
            let real = fs::canonicalize(path).map_err(failed)?;
            (real, Some(Rights::of(&file).map_err(failed)?))
        }
        Err(error) if error.kind() == ErrorKind::NotFound && fs::symlink_metadata(path).is_err() => (path.to_path_buf(), None),
        Err(error) => return Err(failed(error)),
    };
    if path.file_name().is_none() {
        return Err(refused(format!("{} is not the name of a file", shown(&path))));
    }
    let folder = match path.parent() {
        Some(folder) if !folder.as_os_str().is_empty() => folder.to_path_buf(),
        _ => PathBuf::from("."),
    };
    let secret = random_key().map_err(|_| refused("the system gives no random bytes"))?;
    let digits: String = secret[..16].iter().map(|byte| format!("{byte:02x}")).collect();
    let hidden = folder.join(format!(".vintage-{digits}"));

    stop.listen()?;
    let mode = if rights.is_some() { FOR_OWNER } else { mode };
    let file = OpenOptions::new().write(true).create_new(true).mode(mode).open(&hidden).map_err(|error| {
        refused(format!("{}: no new file can be made in this folder, and the output is one until it is whole: {error}", shown(&folder)))
    })?;
    let is_new = rights.is_none();
    if let Some(rights) = rights {
        if let Err(error) = rights.give(&file) {
            let _ = fs::remove_file(&hidden);
            let path = shown(&path);
            return Err(refused(format!("{path}: a new file can't get the owner and the rights of this one, so take another name: {error}")));
        }
    }
    Ok(Place::Hidden(Hidden { file, hidden, path, folder, is_new, left: most_bytes() }))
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

/// Writes a new file, and never over another one.
pub fn write_new(path: &Path, mode: u32, text: &[u8]) -> Result<(), Failure> {
    let failed = |error: io::Error| at(path, &error);
    left_after(most_bytes(), text).map_err(failed)?;
    let mut file = OpenOptions::new().write(true).create_new(true).mode(mode).open(path).map_err(|error| {
        if error.kind() == ErrorKind::AlreadyExists {
            refused(format!("{} is there already, and `keygen` never replaces a file", shown(path)))
        } else {
            failed(error)
        }
    })?;
    file.write_all(text).and_then(|()| file.sync_all()).map_err(|error| {
        let _ = fs::remove_file(path);
        failed(error)
    })
}
