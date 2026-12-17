//! Exercise the actual writer and restart path in disposable memory.
//! Only the store is simulated. Receipts are for comparison, never dispatch.
use super::{invalid, Checked, Committed, Event, Head, Identity, Journal, JournalRule, Owner, Store};
use super::{pending::Pending, Reopen, Recovered, SingleFlight};
use std::fmt;
use std::io::{self, Cursor, ErrorKind};

/// Which part of a single submitted frame survives the interruption.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Cut {
    Before,
    /// Keep exactly this many bytes including the length prefix. Must be
    /// strictly inside the frame. Resolution should fail with UnexpectedEof.
    Inside(usize),
    LostReply,
}

#[derive(Default)]
struct Memory {
    bytes: Vec<u8>,
    cut: Option<Cut>,
}

// The failed commit consumes the writer. Carry just the surviving bytes
// through the I/O error so no speculative owner or receipt can escape.
struct Interrupted(Vec<u8>);

impl fmt::Display for Interrupted {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "simulated interruption after {} journal bytes", self.0.len())
    }
}

impl fmt::Debug for Interrupted {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        fmt::Display::fmt(self, f)
    }
}

impl std::error::Error for Interrupted {}

impl Store for Memory {
    fn persist(&mut self, frame: &[u8]) -> io::Result<()> {
        let n = match self.cut {
            None => {
                self.bytes.extend_from_slice(frame);
                return Ok(());
            }
            Some(Cut::Before) => 0,
            Some(Cut::LostReply) => frame.len(),
            Some(Cut::Inside(n)) if n > 0 && n < frame.len() => n,
            _ => return Err(invalid("interruption outside frame")),
        };
        self.bytes.extend_from_slice(&frame[..n]);
        Err(io::Error::other(Interrupted(std::mem::take(&mut self.bytes))))
    }
}

/// A single simulated partition. Keep inputs and the failure schedule
/// outside the journal. Rule clones must preserve the pinned revision.
pub struct Simulation<'a, R: JournalRule> {
    id: Identity<'a>,
    rule: R,
    writer: Journal<R, Memory>,
}

impl<R: JournalRule> AsRef<Owner<R>> for Simulation<'_, R> {
    fn as_ref(&self) -> &Owner<R> {
        self.writer.owner()
    }
}

impl<'a, R: JournalRule + Clone> Simulation<'a, R> {
    pub fn new(id: Identity<'a>, rule: R) -> io::Result<Self> {
        let writer = Journal::create(Memory::default(), id, rule.clone())?;
        Ok(Self { id, rule, writer })
    }

    pub fn bytes(&self) -> &[u8] {
        &self.writer.store.bytes
    }

    /// Detach the simulated bytes for an independent reader. This does
    /// not establish persistence or issue any delivery authority.
    pub fn into_bytes(self) -> Vec<u8> {
        self.writer.store.bytes
    }

    /// Exercise the production snapshot codec at a complete boundary.
    pub fn snapshot(&self, out: impl io::Write) -> io::Result<super::SnapshotPin>
    where
        R::State: serde::de::DeserializeOwned + PartialEq,
    {
        self.writer.snapshot(out)
    }

    pub fn head(&self) -> &Head {
        self.writer.head()
    }

    pub fn owner(&self) -> &Owner<R> {
        self.writer.owner()
    }

    /// Discard the owner and reopen the bytes at the exact committed head.
    pub fn restart(self) -> io::Result<Self> {
        self.reopen(Reopen::Resume)
    }

    /// Recover outstanding requests with the same checks as the local writer.
    pub fn restart_pending(self) -> io::Result<Recovered<R, Self>>
    where
        R: SingleFlight,
    {
        let mut pending = Pending::default();
        let writer = self.reopen(Reopen::Project(&mut pending, None))?;
        Ok(Recovered::new(writer, pending))
    }

    fn reopen(mut self, mode: Reopen<'_, R>) -> io::Result<Self> {
        let Journal { store, head, .. } = self.writer;
        let (checked, _) = Checked::read(Cursor::new(&store.bytes), self.id, self.rule.clone(), &head, mode)?;
        self.writer = checked.attach(store);
        Ok(self)
    }

    /// Submit one complete group. A lost response must resolve to the
    /// original receipts. Only a verified absence in this lossless store
    /// permits one resubmission. A torn frame ends the experiment.
    pub fn submit(
        mut self,
        inputs: &[Event<R::Input>],
        cut: Option<Cut>,
    ) -> io::Result<(Self, Committed<R>)> {
        let previous = self.head().clone();
        self.writer.store.cut = cut;
        let (writer, committed) = match self.writer.commit(previous.next, inputs) {
            Ok(result) if cut.is_none() => result,
            Ok(_) => return Err(invalid("interrupted writer issued receipts")),
            Err(error) => {
                let Interrupted(bytes) = error.downcast::<Interrupted>()?;
                let restored = Checked::read(
                    Cursor::new(&bytes), self.id, self.rule.clone(), &previous, Reopen::Resolve(inputs),
                );
                let (checked, resolved) = match restored {
                    Err(e) if matches!(cut, Some(Cut::Inside(_))) && e.kind() == ErrorKind::UnexpectedEof => {
                        return Err(e);
                    }
                    Err(e) => return Err(invalid(format!("resolution failed: {e}"))),
                    Ok(result) => result,
                };
                let writer = checked.attach(Memory { bytes, cut: None });
                match (cut, resolved) {
                    (Some(Cut::Before), None) => writer.commit(previous.next, inputs)?,
                    (Some(Cut::LostReply), Some(receipts)) => (writer, receipts),
                    _ => return Err(invalid("resolution disagrees with injected interruption")),
                }
            }
        };
        self.writer = writer;
        Ok((self, committed))
    }
}

/// Run independent, precomputed trials in contiguous chunks. Return
/// outcomes in schedule order, including the first failure, regardless of
/// completion order. Keep external actions out of the trial function.
pub fn sweep<T: Sync, U: Send>(
    schedule: &[T],
    lanes: usize,
    run: impl Fn(usize, &T) -> io::Result<U> + Sync,
) -> io::Result<Vec<U>> {
    if lanes == 0 {
        return Err(invalid("simulation needs at least one lane"));
    }
    if lanes == 1 || schedule.len() < 2 {
        return schedule.iter().enumerate().map(|(i, trial)| run(i, trial)).collect();
    }
    let run = &run;
    let width = schedule.len().div_ceil(lanes);
    std::thread::scope(|scope| {
        let mut jobs = Vec::new();
        for (block, chunk) in schedule.chunks(width).enumerate() {
            jobs.push(std::thread::Builder::new().spawn_scoped(scope, move || {
                chunk.iter().enumerate().map(|(i, trial)| run(block * width + i, trial))
                    .collect::<io::Result<Vec<U>>>()
            })?);
        }
        let mut out = Vec::with_capacity(schedule.len());
        for job in jobs {
            out.extend(job.join().map_err(|_| io::Error::other("simulation thread panicked"))??);
        }
        Ok(out)
    })
}
