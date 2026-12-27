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
pub const STANDARD_INPUT: u32 = 0;
pub const STANDARD_OUTPUT: u32 = 1;
/// The bits of a mode that say what kind of file it is.
const KINDS: u32 = 0o170000;
const FILE: u32 = 0o100000;
const PIPE: u32 = 0o010000;

const ENDING: [Signal; 6] =
    [Signal::Interrupt, Signal::Terminate, Signal::Hangup, Signal::Quit, Signal::User1, Signal::User2];

/// The signals that end the program, once it has a hidden file to remove. Until then they end it by themselves.
pub struct Stop {
    signals: Option<Signals>,
}

impl Stop {
    pub fn new() -> Stop {
        Stop { signals: None }
    }

    pub fn listen(&mut self) -> Result<(), Failure> {
        let ignored = ignored_signals();
        let mut signals = Vec::new();
        for signal in ENDING {
            if ignored >> (signal.number() - 1) & 1 == 0 {
                signals.push(signal);
            }
        }
        self.signals = Some(Signals::new(&signals).map_err(|error| refused(format!("signals can't be received: {error}")))?);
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
            let answer = linux::poll(&mut entries, 2, FOREVER);
            if answer == INTERRUPTED {
                continue;
            }
            if answer < 0 {
                let error = io::Error::from_raw_os_error(answer.wrapping_neg() as i32);
                return Err(refused(format!("can't wait for input: {error}")));
            }
            break;
        }
        if entries[6] == 0 { Ok(()) } else { Err(refused("it was interrupted")) }
    }
}

/// A bit for each signal that whoever started the program wants to be ignored, as `nohup` does. To receive one would undo that.
fn ignored_signals() -> u64 {
    let status = std::fs::read_to_string("/proc/self/status").unwrap_or_default();
    let line = status.lines().find_map(|line| line.strip_prefix("SigIgn:"));
    line.and_then(|digits| u64::from_str_radix(digits.trim(), 16).ok()).unwrap_or_default()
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
        // It can be opened, and only reading it fails.
        if file.metadata().is_ok_and(|status| status.is_dir()) {
            return Err(refused(format!("{} is a folder, and a file is needed", crate::failure::shown(path))));
        }
        Ok(Input { file: Some(file), path: path.to_path_buf() })
    }

    fn descriptor(&self) -> u32 {
        self.file.as_ref().map_or(STANDARD_INPUT, |file| file.as_raw_fd().cast_unsigned())
    }

    pub fn status(&self) -> Option<Status> {
        Status::of_open(self.descriptor())
    }

    /// A producer on a pipe may wait for our output before sending another byte.
    pub fn readable(&self) -> bool {
        let [a, b, c, d] = self.descriptor().to_le_bytes();
        let mut entry = [a, b, c, d, READABLE, 0, 0, 0];
        linux::poll(&mut entry, 1, 0) > 0
    }

    /// Nothing at the end.
    pub fn read(&mut self, stop: &Stop) -> Result<Vec<u8>, Failure> {
        let file = self.descriptor();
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
}

/// Which file it is, whatever its names are, and of what kind.
#[derive(Clone, Copy)]
pub struct Status {
    device: u64,
    inode: u64,
    mode: u32,
}

impl Status {
    pub fn of(path: &Path) -> io::Result<Status> {
        Ok(Self::from_metadata(&std::fs::metadata(path)?))
    }

    pub fn from_metadata(status: &std::fs::Metadata) -> Status {
        Status { device: status.dev(), inode: status.ino(), mode: status.mode() }
    }

    pub fn of_open(file: u32) -> Option<Status> {
        // A `struct stat`, which begins with the device, the inode, the number of names and the mode.
        let mut status = [0; 144];
        if linux::fstat(file, &mut status) != 0 {
            return None;
        }
        let word = |at: usize| status.get(at..)?.first_chunk::<8>().map(|bytes| u64::from_le_bytes(*bytes));
        Some(Status { device: word(0)?, inode: word(8)?, mode: word(24)? as u32 })
    }

    pub fn is_file(self) -> bool {
        self.mode & KINDS == FILE
    }

    pub fn is_pipe(self) -> bool {
        self.mode & KINDS == PIPE
    }

    /// Whether it is a file that others on this computer may read.
    pub fn others_read(self) -> bool {
        self.is_file() && self.mode & 0o044 != 0
    }
}

/// Whether both are there, and are one file. Its mode can change between two looks.
pub fn is_same(one: Option<Status>, other: Option<Status>) -> bool {
    one.zip(other).is_some_and(|(one, other)| (one.device, one.inode) == (other.device, other.inode))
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
