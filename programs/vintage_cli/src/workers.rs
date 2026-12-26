//! One piece per worker. The reader takes answers in the order it sent the pieces.

use std::collections::VecDeque;
use std::sync::Arc;
use std::lang::rust::native::sync::{Condvar, Mutex};
use std::lang::rust::native::thread::{self, JoinHandle};
use vintage::Piece;

struct Slot {
    state: Mutex<State>,
    changed: Condvar,
}

#[derive(Default)]
struct State {
    pending: Option<Piece>,
    answer: Option<Vec<u8>>,
    stop: bool,
}

impl Slot {
    fn run(&self) {
        loop {
            let mut state = self.changed.wait_while(self.state.lock(), |s| !s.stop && s.pending.is_none());
            if state.stop {
                return;
            }
            if let Some(piece) = state.pending.take() {
                drop(state);
                let bytes = piece.seal();
                self.state.lock().answer = Some(bytes);
                self.changed.notify_one();
            }
        }
    }
}

struct Worker {
    slot: Arc<Slot>,
    thread: JoinHandle<()>,
}

impl Worker {
    fn start() -> Option<Worker> {
        let slot = Arc::new(Slot { state: Mutex::new(State::default()), changed: Condvar::new() });
        let other = slot.clone();
        let thread = thread::Builder::new().spawn(move || other.run()).ok()?;
        Some(Worker { slot, thread })
    }

    fn send(&self, piece: Piece) {
        self.slot.state.lock().pending = Some(piece);
        self.slot.changed.notify_one();
    }

    fn receive(&self) -> Vec<u8> {
        loop {
            let mut state = self.slot.changed.wait_while(self.slot.state.lock(), |s| s.answer.is_none());
            if let Some(bytes) = state.answer.take() {
                return bytes;
            }
        }
    }

    fn stop(self) {
        self.slot.state.lock().stop = true;
        self.slot.changed.notify_one();
        let _ = self.thread.join();
    }
}

pub struct Queue {
    idle: Vec<Worker>,
    busy: VecDeque<Worker>,
}

impl Queue {
    pub fn new() -> Queue {
        let mut idle = Vec::new();
        let cores = thread::available_parallelism().map_or(1, |count| count.get());
        if cores > 1 {
            for _ in 0..cores.min(3) {
                let Some(worker) = Worker::start() else { break };
                idle.push(worker);
            }
        }
        Queue { idle, busy: VecDeque::new() }
    }

    pub fn pending(&self) -> bool {
        !self.busy.is_empty()
    }

    pub fn send(&mut self, piece: Piece) -> Option<Vec<u8>> {
        let ready = if self.idle.is_empty() { self.receive() } else { None };
        let Some(worker) = self.idle.pop() else { return Some(piece.seal()) };
        worker.send(piece);
        self.busy.push_back(worker);
        ready
    }

    pub fn receive(&mut self) -> Option<Vec<u8>> {
        let worker = self.busy.pop_front()?;
        let bytes = worker.receive();
        self.idle.push(worker);
        Some(bytes)
    }

    pub fn stop(mut self) {
        while let Some(worker) = self.busy.pop_front() {
            worker.stop();
        }
        while let Some(worker) = self.idle.pop() {
            worker.stop();
        }
    }
}
