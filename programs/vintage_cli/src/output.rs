//! Where the bytes go.
//!
//! A file is written under a hidden name in the same folder, and gets its own name only when it is whole and on the disk. So
//! until then what was there stays. Whatever isn't a regular file, such as a pipe, gets each part at once.

use crate::failure::{Failure, NOT_WHOLE, at, refused, shown};
use crate::input::Stop;
use crate::rights::Rights;
use randomness::random_key;
use std::fs::{self, File, OpenOptions};
use std::io::{self, ErrorKind, Write};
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
            Place::Hidden(hidden) => hidden.file.write_all(bytes).map_err(|error| at(&hidden.path, &error)),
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
        let Hidden { file, hidden, path, folder } = match self.place {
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
            file.sync_all().and_then(|()| fs::rename(&hidden, &path)).map_err(|error| at(&path, &error))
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
    // So that a link stays one, and what it leads to is replaced.
    let (path, rights) = match fs::canonicalize(path) {
        Ok(real) => {
            // It fails for a folder, and for a file that is protected.
            let file = OpenOptions::new().write(true).open(&real).map_err(failed)?;
            if !file.metadata().map_err(failed)?.is_file() {
                return Ok(Place::Stream(file, real));
            }
            let rights = Rights::of(&file).map_err(failed)?;
            (real, Some(rights))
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
    if let Some(rights) = rights {
        if let Err(error) = rights.give(&file) {
            let _ = fs::remove_file(&hidden);
            let path = shown(&path);
            return Err(refused(format!("{path}: a new file can't get the owner and the rights of this one, so take another name: {error}")));
        }
    }
    Ok(Place::Hidden(Hidden { file, hidden, path, folder }))
}

/// Writes a new file that only its owner may read, and never over another one.
pub fn write_new(path: &Path, text: &[u8]) -> Result<(), Failure> {
    let failed = |error: io::Error| at(path, &error);
    let mut file = OpenOptions::new().write(true).create_new(true).mode(FOR_OWNER).open(path).map_err(|error| {
        if error.kind() == ErrorKind::AlreadyExists {
            refused(format!("{} is there already, and a file of keys is never replaced", shown(path)))
        } else {
            failed(error)
        }
    })?;
    file.write_all(text).and_then(|()| file.sync_all()).map_err(|error| {
        let _ = fs::remove_file(path);
        failed(error)
    })
}
