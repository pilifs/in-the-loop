//! Exercise the actual writer and restart path in disposable memory.
//! Only the store is simulated. Receipts are for comparison, never dispatch.
use super::{invalid, Checked, Committed, Event, Head, Identity, Journal, JournalRule, Owner, Store};
use super::{pending::Pending, Reopen, Recovered, SingleFlight};
use serde::de::DeserializeOwned;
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

/// An empty, disposable store for an uninterrupted control. Only the
/// simulator can arm an interruption. Nothing is written outside memory.
#[derive(Default)]
pub struct Memory {
    bytes: Vec<u8>,
    cut: Option<Cut>,
}

impl<R: JournalRule> Journal<R, Memory> {
    /// Complete control, including the registration frame.
    pub fn bytes(&self) -> &[u8] {
        &self.store.bytes
    }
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

// Keep the serial and grouped controls available to downstream models.
impl super::grouped::GroupStore for Memory {
    fn persist_groups(&mut self, start: u64, frames: &[u8]) -> io::Result<()> {
        if self.bytes.len() as u64 != start {
            return Err(invalid("journal extent changed"));
        }
        self.persist(frames)
    }
}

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
        let (writer, group) = submit(self.writer, inputs, cut, |bytes, prior| {
            Checked::read(Cursor::new(bytes), self.id, self.rule.clone(), prior, Reopen::Resolve(inputs))
        })?;
        self.writer = writer;
        Ok((self, group))
    }
}

// Both cold and checkpointed trials go through the same writer, failure
// injection, resolution and retry gate. Only the source of the prefix varies.
fn submit<R: JournalRule>(
    mut writer: Journal<R, Memory>, inputs: &[Event<R::Input>], cut: Option<Cut>,
    resolve: impl FnOnce(&[u8], &Head) -> io::Result<(Checked<R>, Option<Committed<R>>)>,
) -> io::Result<(Journal<R, Memory>, Committed<R>)> {
    let previous = writer.head().clone();
    writer.store.cut = cut;
    let bytes = match writer.commit(previous.next, inputs) {
        Ok(result) if cut.is_none() => return Ok(result),
        Ok(_) => return Err(invalid("interrupted writer issued receipts")),
        Err(error) => error.downcast::<Interrupted>()?.0,
    };
    let (checked, resolved) = match resolve(&bytes, &previous) {
        Err(e) if matches!(cut, Some(Cut::Inside(_))) && e.kind() == ErrorKind::UnexpectedEof => return Err(e),
        Err(e) => return Err(invalid(format!("resolution failed: {e}"))),
        Ok(result) => result,
    };
    let writer = checked.attach(Memory { bytes, cut: None });
    match (cut, resolved) {
        (Some(Cut::Before), None) => writer.commit(previous.next, inputs),
        (Some(Cut::LostReply), Some(receipts)) => Ok((writer, receipts)),
        _ => Err(invalid("resolution disagrees with injected interruption")),
    }
}

/// A trusted simulation boundary captured in this process. It holds the
/// tracked snapshot and immutable rule, independent of the original store.
/// As for [Simulation], rule clones must preserve the exact configuration.
pub struct Checkpoint<R: SingleFlight> {
    rule: R,
    slots: u32,
    image: super::snapshot::Image,
}

/// A disposable suffix. It cannot be attached to the original store.
pub struct Window<'a, R: SingleFlight> {
    base: &'a Checkpoint<R>,
    log: Journal<R, Memory>,
}

impl<R: SingleFlight> AsRef<Owner<R>> for Window<'_, R> {
    fn as_ref(&self) -> &Owner<R> {
        self.log.owner()
    }
}

/// A window with all outstanding effects at its current position.
pub type Trial<'a, R> = Recovered<R, Window<'a, R>>;

impl<R: SingleFlight + Clone> Checkpoint<R>
where
    R::State: DeserializeOwned + PartialEq,
    R::Effect: DeserializeOwned + PartialEq,
{
    /// Only confirmed state and the corresponding outstanding requests
    /// enter the image, even if the source has another proposal in flight.
    pub fn capture<S>(source: &Recovered<R, Journal<R, S>>) -> io::Result<Self> {
        Self::freeze(&source.writer, &source.pending)
    }

    fn freeze<S>(log: &Journal<R, S>, pending: &Pending<R::Effect>) -> io::Result<Self> {
        Ok(Self {
            rule: log.owner().rule.clone(), slots: log.owner().states.len() as u32,
            image: super::snapshot::Image::capture(log, pending)?,
        })
    }

    pub fn head(&self) -> &Head {
        self.image.head()
    }

    /// Start one independent trial from the original committed cut.
    pub fn start(&self) -> io::Result<Trial<'_, R>> {
        self.reopen(Memory::default(), self.head())
    }

    fn read(
        &self, bytes: &[u8], prior: &Head, attempted: Option<&[Event<R::Input>]>,
        pending: &mut Pending<R::Effect>,
    ) -> io::Result<(Checked<R>, Option<Committed<R>>)> {
        let base = self.image.restore(self.rule.clone(), self.slots, pending)?;
        let mode = Reopen::Project(pending, attempted);
        let (mut checked, resolved) = Checked::finish(
            Cursor::new(bytes), base.header, base.owner, base.parent, prior, mode,
        )?;
        // The cursor counts only successor bytes. Preserve the absolute
        // position for the next commit and for checkpoints of this trial.
        checked.end = base.end.checked_add(checked.end).ok_or_else(|| invalid("journal length overflow"))?;
        Ok((checked, resolved))
    }

    fn reopen(&self, memory: Memory, head: &Head) -> io::Result<Trial<'_, R>> {
        let mut pending = Pending::default();
        let (checked, _) = self.read(&memory.bytes, head, None, &mut pending)?;
        Ok(Recovered::new(Window { base: self, log: checked.attach(memory) }, pending))
    }
}

impl<R: SingleFlight + Clone> Trial<'_, R>
where
    R::State: DeserializeOwned + PartialEq,
    R::Effect: DeserializeOwned + PartialEq,
{
    pub fn head(&self) -> &Head {
        self.writer.log.head()
    }

    /// Only complete successor frames, with original positions and links.
    pub fn suffix(&self) -> &[u8] {
        self.writer.log.bytes()
    }

    /// Discard all mutable state and verify the exact suffix and EOF.
    pub fn restart(self) -> io::Result<Self> {
        let Window { base, log } = self.writer;
        base.reopen(log.store, &log.head)
    }

    /// Rotate the recovery boundary or explore several continuations.
    pub fn checkpoint(&self) -> io::Result<Checkpoint<R>> {
        Checkpoint::freeze(&self.writer.log, &self.pending)
    }

    /// Encode this cut in the ordinary pending snapshot format.
    /// Like all simulated records it carries no delivery authority.
    pub fn snapshot(&self, out: impl io::Write) -> io::Result<super::SnapshotPin> {
        self.pending.snapshot(&self.writer.log, out)
    }

    /// Submit a whole group. All outstanding effects keep their original
    /// keys. A torn frame or invalid settlement consumes this trial alone.
    pub fn submit(
        self, inputs: &[Event<R::Input>], cut: Option<Cut>,
    ) -> io::Result<(Self, Vec<R::Decision>)> {
        let Self { writer: Window { base, log }, mut pending } = self;
        let (log, group) = submit(log, inputs, cut, |bytes, prior| {
            pending = Pending::default();
            base.read(bytes, prior, Some(inputs), &mut pending)
        })?;
        let decisions = pending.advance(inputs, group)?;
        Ok((Recovered::new(Window { base, log }, pending), decisions))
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
