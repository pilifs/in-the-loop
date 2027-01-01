//! Follow an external log when a deterministic rule admits just one
//! successful sequence. Prepare the exact bytes and projection at each
//! position once. A preview is never a committed record. Only the caller
//! can establish a successful conditional append or a fenced read.
//!
//! The adapter's encoding must bind the position, previous record digest
//! and event. State values must not permit mutation through shared access.
use super::{sha256_hex, Head};

#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub enum Mismatch {
    /// One-based position of the first unexpected record.
    Position(usize),
    Head,
    Outputs,
}

struct Entry<S> {
    bytes: Vec<u8>,
    head: Head,
    state: S,
}

/// A prepared history, independent of which records have been observed.
pub struct Sequence<S> {
    start: Head,
    initial: S,
    entries: Vec<Entry<S>>,
}

impl<S> Sequence<S> {
    pub fn new(header: &[u8], initial: S) -> Self {
        Self {
            start: Head { next: 0, sha256: sha256_hex(header) },
            initial,
            entries: Vec::new(),
        }
    }

    /// The last *predicted* boundary, for encoding its successor.
    pub fn end(&self) -> &Head {
        self.at(self.entries.len()).0
    }

    pub fn push(&mut self, bytes: Vec<u8>, state: S) {
        let head = Head { next: self.entries.len() as u64 + 1, sha256: sha256_hex(&bytes) };
        self.entries.push(Entry { bytes, head, state });
    }

    pub fn follow(self) -> Cursor<S> {
        Cursor { sequence: self, accepted: 0 }
    }

    fn at(&self, n: usize) -> (&Head, &S) {
        if n == 0 {
            (&self.start, &self.initial)
        } else {
            let row = &self.entries[n - 1];
            (&row.head, &row.state)
        }
    }

    fn verify<'a>(&self, mut n: usize, records: impl IntoIterator<Item = &'a [u8]>)
        -> Result<usize, Mismatch>
    {
        for raw in records {
            if !self.entries.get(n).is_some_and(|row| row.bytes == raw) {
                return Err(Mismatch::Position(n + 1));
            }
            n += 1;
        }
        Ok(n)
    }
}

/// Only records confirmed since the header are visible through this view.
pub struct Cursor<S> {
    sequence: Sequence<S>,
    accepted: usize,
}

impl<S> Cursor<S> {
    pub fn head(&self) -> &Head {
        self.sequence.at(self.accepted).0
    }

    pub fn state(&self) -> &S {
        self.sequence.at(self.accepted).1
    }

    pub fn records(&self) -> impl ExactSizeIterator<Item = &[u8]> {
        self.sequence.entries[..self.accepted].iter().map(|row| row.bytes.as_slice())
    }

    /// Independently audit a complete prefix without moving this cursor.
    pub fn check<'a>(&self, records: impl IntoIterator<Item = &'a [u8]>, head: &str)
        -> Result<&S, Mismatch>
    {
        let n = self.sequence.verify(0, records)?;
        let (expected, state) = self.sequence.at(n);
        if expected.sha256 != head {
            return Err(Mismatch::Head);
        }
        Ok(state)
    }

    pub fn preview(&self) -> Option<&[u8]> {
        Some(&self.sequence.entries.get(self.accepted)?.bytes)
    }

    /// Supply only records confirmed by the store. Validate the complete
    /// batch before exposing any new state.
    pub fn accept<'a>(&mut self, records: impl IntoIterator<Item = &'a [u8]>) -> Result<(), Mismatch> {
        self.accepted = self.sequence.verify(self.accepted, records)?;
        Ok(())
    }

    /// Reconnect after at most one uncertain append. The store must fence
    /// the read and check the previous head at its original position. The
    /// suffix may contain only the exact attempted record, if any. Check
    /// the end of the read and reconcile the *resulting* projection before
    /// advancing. An empty suffix establishes absence only at this fence.
    pub fn resolve<'a>(
        &mut self, attempted: Option<&[u8]>, suffix: impl IntoIterator<Item = &'a [u8]>,
        end: &Head, reconcile: impl FnOnce(&S) -> bool,
    ) -> Result<bool, Mismatch> {
        if attempted.is_some() && attempted != self.preview() {
            return Err(Mismatch::Position(self.accepted + 1));
        }
        let mut records = suffix.into_iter();
        let mut n = self.accepted;
        if let Some(record) = records.next() {
            if Some(record) != attempted {
                return Err(Mismatch::Position(n + 1));
            }
            n += 1;
            if records.next().is_some() {
                return Err(Mismatch::Position(n + 1));
            }
        }
        let (head, state) = self.sequence.at(n);
        if head != end {
            return Err(Mismatch::Head);
        }
        if !reconcile(state) {
            return Err(Mismatch::Outputs);
        }
        let changed = n != self.accepted;
        self.accepted = n;
        Ok(changed)
    }
}
