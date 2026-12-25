//! Where the bytes come from, and the signals that end the program.

use crate::failure::{Failure, at, refused};
use std::fs::File;
use std::io;
use std::os::fd::{AsFd, AsRawFd};
use std::os::linux;
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};
use std::signal::{Signal, Signals};

/// What is read at once.
const PART: usize = 65536;
const INTERRUPTED: isize = -4;
const READABLE: u8 = 1;
const STANDARD_INPUT: u32 = 0;

/// The signals that end the program, once it has a hidden file to remove. Until then they end it by themselves.
pub struct Stop {
    signals: Option<Signals>,
}

impl Stop {
    pub fn new() -> Stop {
        Stop { signals: None }
    }

    pub fn listen(&mut self) -> Result<(), Failure> {
        let signals = Signals::new(&[Signal::Interrupt, Signal::Terminate, Signal::Hangup, Signal::Quit]);
        self.signals = Some(signals.map_err(|error| refused(format!("signals can't be received: {error}")))?);
        Ok(())
    }

    /// Waits until the file can be read. It fails if a signal came first.
    fn wait_for(&self, file: u32) -> Result<(), Failure> {
        let Some(signals) = &self.signals else { return Ok(()) };
        const FOREVER: u32 = u32::MAX;
        let [a, b, c, d] = signals.as_fd().as_raw_fd().to_le_bytes();
        let [e, f, g, h] = file.to_le_bytes();
        let mut entries;
        loop {
            // Four bytes for the file, two for what is asked and two for the answer.
            entries = [a, b, c, d, READABLE, 0, 0, 0, e, f, g, h, READABLE, 0, 0, 0];
            if linux::poll(&mut entries, 2, FOREVER) != INTERRUPTED {
                break;
            }
        }
        if entries[6] == 0 { Ok(()) } else { Err(refused("it was interrupted")) }
    }
}

pub struct Input {
    file: Option<File>,
    path: PathBuf,
}

impl Input {
    pub fn open(path: Option<&Path>) -> Result<Input, Failure> {
        let Some(path) = path else {
            return Ok(Input { file: None, path: PathBuf::from("the standard input") });
        };
        let file = File::open(path).map_err(|error| at(path, &error))?;
        Ok(Input { file: Some(file), path: path.to_path_buf() })
    }

    /// Nothing at the end.
    pub fn read(&mut self, stop: &Stop) -> Result<Vec<u8>, Failure> {
        let file = self.file.as_ref().map_or(STANDARD_INPUT, |file| file.as_raw_fd().cast_unsigned());
        stop.wait_for(file)?;
        let mut part = vec![0; PART];
        loop {
            let answer = linux::read(file, &mut part);
            if answer == INTERRUPTED {
                continue;
            }
            let count = usize::try_from(answer).map_err(|_| at(&self.path, &io::Error::from_raw_os_error(answer.wrapping_neg() as i32)))?;
            part.truncate(count);
            return Ok(part);
        }
    }

    /// Whether `path` stands for the file that is read here.
    pub fn is_same_as(&self, path: &Path) -> bool {
        let (Some(file), Ok(other)) = (&self.file, std::fs::metadata(path)) else { return false };
        other.is_file() && file.metadata().is_ok_and(|own| (own.dev(), own.ino()) == (other.dev(), other.ino()))
    }
}

/// All of a small file, such as one of keys.
pub fn whole(path: Option<&Path>, most: usize) -> Result<(Vec<u8>, Input), Failure> {
    let mut input = Input::open(path)?;
    let mut bytes = Vec::new();
    loop {
        let part = input.read(&Stop::new())?;
        if part.is_empty() {
            return Ok((bytes, input));
        }
        bytes.extend_from_slice(&part);
        if bytes.len() > most {
            return Err(refused(format!("{}: this is too long for a file of keys", crate::failure::shown(&input.path))));
        }
    }
}

impl Input {
    /// What others may do with a file, if it is one.
    pub fn mode(&self) -> Option<u32> {
        let status = self.file.as_ref()?.metadata().ok()?;
        status.is_file().then(|| status.mode() & 0o777)
    }
}
