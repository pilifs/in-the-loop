//! One owner per experimental stream. Assumes a trusted private directory.
//! Fully verify on open. Keep the resulting writer warm across commits.
use super::{
    lanes::{self, Position},
    on, read, recovery::Slot, registered, Observation, Observe, Registration, Result, Witness, LANES, LEASE, LOG,
};
use itl_engine::{
    journal::{simulation::Memory, Head, History, Journal, LocalResume},
    Event,
};
use std::{
    collections::HashMap,
    fs::{File, TryLockError},
    io::{BufRead, BufWriter, Read, Write},
    os::unix::fs::FileExt,
    path::{Path, PathBuf},
    time::{Duration, Instant, SystemTime},
};

type Positions = [Position; LANES];
pub(super) const MAX_ROWS: u64 = 500_000; // bound this one-segment lab and its RAM map
const BULK_LIMIT: u64 = 1024 * 1024;
pub(super) const MAX_BATCH: usize = 1024;
const PER_LANE: usize = MAX_BATCH / LANES;
type Identities = HashMap<String, (itl_standard::Id, String, String)>;

struct Owner {
    dir: PathBuf,
    _lock: File,
    body: File,
    reg: Registration,
    pin: Witness,
    journal: Journal<Observe>,
    slot: Slot,
    seen: Identities,
}

pub(super) fn identities(history: &History<Observe>) -> Result<Identities> {
    let mut seen = HashMap::new();
    for (events, _) in history.groups() {
        let [event] = events else {
            return Err("unexpected group".into());
        };
        let row = &event.input;
        row.validate()?;
        if seen
            .insert(row.id.clone(), (row.session, row.client.clone(), row.kind.clone()))
            .is_some()
        {
            return Err("duplicate in canonical stream".into());
        }
    }
    Ok(seen)
}

impl Owner {
    fn open(root: &Path) -> Result<(Self, History<Observe>)> {
        let (dir, reg) = registered(root)?;
        let lock = File::open(&dir)?;
        lock.try_lock()?;
        let mut pin = Witness::open(&dir, &reg.stream)?;
        let path = dir.join(LOG);
        let body = read(&path)?;
        let size = body.metadata()?.len();
        if size < pin.end || pin.head.next > MAX_ROWS {
            return Err("journal and witness disagree or lab cap exceeded, preserve both".into());
        }
        let slot = Slot::open(&dir)?;
        if size > pin.end {
            slot.reconcile(&dir, &reg, &mut pin)?;
        }
        let (history, resume) = LocalResume::prepare(&path, reg.identity(), Observe, &pin.head)?;
        let seen = identities(&history)?;
        let journal = resume.resume(&path)?;
        if journal.committed_bytes() != pin.end {
            return Err("journal and witness length disagree, preserve both".into());
        }
        pin.republish(&dir)?;
        Ok((
            Self {
                dir,
                _lock: lock,
                body,
                reg,
                pin,
                journal,
                slot,
                seen,
            },
            history,
        ))
    }

    // The ID covers the source occurrence and the reduced fact must agree.
    // No guessed equality from timestamps. A fatal error consumes the owner.
    fn prepare(&mut self, row: Observation, events: &mut Vec<Event<Observation>>) -> Result<()> {
        row.validate()?;
        let facts = (row.session, row.client.clone(), row.kind.clone());
        if let Some(old) = self.seen.get(&row.id) {
            if *old != facts {
                return Err("conflicting observation ID".into());
            }
        } else {
            self.seen.insert(row.id.clone(), facts);
            events.push(Event { run: 0, input: row });
        }
        Ok(())
    }

    // An exact retry still reports a committed head. Check both private
    // boundaries even if the request writes no frames or only a cursor.
    // Earlier blocks remain covered by the full cold check.
    fn check_boundary(&self) -> Result<()> {
        self.pin.check_tail()?;
        let meta = self.body.metadata()?;
        crate::check_private(&meta, false)?;
        let mut tail = [0; 64];
        let start = self.pin.end.checked_sub(64).ok_or("short journal")?;
        self.body.read_exact_at(&mut tail, start)?;
        if meta.len() != self.pin.end || tail != self.pin.head.sha256.as_bytes() {
            return Err("shadow journal boundary changed".into());
        }
        Ok(())
    }

    fn commit(mut self, events: Vec<Event<Observation>>, positions: Positions) -> Result<Self> {
        self.check_boundary()?;
        if self.seen.len() as u64 > MAX_ROWS {
            return Err("shadow segment limit reached".into());
        }
        if !events.is_empty() {
            let groups: Vec<_> = events.iter().map(std::slice::from_ref).collect();
            let first = self.pin.head.next;
            let pin = &mut self.pin;
            let slot = &self.slot;
            let (journal, _) = self.journal.commit_groups_with(
                first,
                &groups,
                move |head, end| {
                    let proposal = pin.prepare(head, end, &positions)?;
                    slot.save(&proposal)?;
                    Ok((pin, proposal))
                },
                |(pin, proposal), _, _| pin.publish(proposal),
            )?;
            self.journal = journal;
        } else if positions != self.pin.positions {
            self.pin
                .advance(self.journal.head(), self.journal.committed_bytes(), &positions)?;
        }
        Ok(self)
    }
}

fn line(out: &mut impl Write, value: &impl serde::Serialize) -> Result<()> {
    serde_json::to_writer(&mut *out, value)?;
    out.write_all(b"\n")?;
    Ok(())
}

/// A page advances a disposable view from an exact verified ancestor.
/// This bounds the transfer and transaction. Opening still audits the whole
/// history. Detach before any output, including an empty page at the tip.
pub fn export(root: &Path, after: Option<Head>, out: impl Write) -> Result<()> {
    const PAGE: u64 = 4096;
    let (owner, history) = Owner::open(root)?;
    let mut header = serde_json::json!({"format":"itl-shadow/v1","stream":owner.reg.stream});
    let mut first = 0;
    let mut end = history.head().clone();
    if let Some(base) = after {
        if base.next > end.next {
            return Err("projection ahead of shadow stream".into());
        }
        // An empty stream is pinned to its own canonical registration.
        let at = |next: u64| -> Result<Head> {
            if next == 0 {
                let initial = Journal::create(Memory::default(), owner.reg.identity(), Observe)?;
                return Ok(initial.head().clone());
            }
            // identities() verified one event per logical group.
            let (_, group) = history.groups().nth(next as usize - 1).ok_or("missing shadow group")?;
            Ok(group.head().clone())
        };
        first = base.next;
        if at(first)? != base {
            return Err("projection is not an ancestor of this shadow stream".into());
        }
        header["format"] = "itl-shadow-page/v1".into();
        header["after"] = serde_json::to_value(base)?;
        if end.next - first > PAGE {
            end = at(first + PAGE)?;
        }
    }
    drop(owner);
    header["next"] = end.next.into();
    header["sha256"] = end.sha256.into();
    let mut out = BufWriter::with_capacity(64 * 1024, out);
    line(&mut out, &header)?;
    for (events, _) in history.groups().skip(first as usize).take((end.next - first) as usize) {
        line(&mut out, &events[0].input)?
    }
    out.flush()?;
    Ok(())
}

/// One LF-terminated JSON array per group commit, one head per reply.
/// A lost reply can be retried with the same IDs. This pipe has no inbox.
pub fn bulk(root: &Path, mut input: impl BufRead, mut out: impl Write) -> Result<()> {
    let mut owner = Owner::open(root)?.0;
    let mut bytes = Vec::new();
    loop {
        bytes.clear();
        if (&mut input).take(BULK_LIMIT + 1).read_until(b'\n', &mut bytes)? == 0 {
            return Ok(());
        }
        if bytes.len() as u64 > BULK_LIMIT || !bytes.ends_with(b"\n") {
            return Err("invalid bulk frame".into());
        }
        let rows: Vec<Observation> = serde_json::from_slice(&bytes).map_err(|_| "invalid bulk input")?;
        if rows.is_empty() || rows.len() > MAX_BATCH {
            return Err("invalid bulk count".into());
        }
        on(root)?;
        let positions = owner.pin.positions;
        let mut events = Vec::with_capacity(rows.len());
        for row in rows {
            owner.prepare(row, &mut events)?;
        }
        owner = owner.commit(events, positions)?;
        line(&mut out, &owner.pin.head)?;
        out.flush()?;
    }
}

fn pull(
    file: &File,
    owner: &mut Owner,
    n: usize,
    pos: &mut Position,
    rows: &mut Vec<Event<Observation>>,
) -> Result<bool> {
    let end = match file.try_lock_shared() {
        Ok(()) => {
            let end = lanes::extent(file);
            file.unlock()?;
            end?
        }
        Err(TryLockError::WouldBlock) => return Ok(false),
        Err(e) => return Err(e.into()),
    };
    // The snapshot end is only an upper bound. Copy each complete frame
    // into private memory and verify before interpreting any field.
    lanes::check(file, *pos, end)?;
    for _ in 0..PER_LANE {
        if pos.0 == end {
            break;
        }
        let (row, after) = lanes::next(file, &owner.reg, n, *pos, end)?;
        owner.prepare(row, rows)?;
        *pos = after;
    }
    Ok(true)
}

// An open descriptor stays valid across a rename. Check the current
// project names before renewing health and when taking the final cut.
fn check_names(root: &Path, reg: &Registration, files: &mut [Option<File>]) -> Result<bool> {
    let dir = lanes::dir(root, false)?;
    let mut intact = true;
    for (n, slot) in files.iter_mut().enumerate() {
        if slot.is_some() && lanes::registered_path(&dir, reg, n).is_err() {
            eprintln!("lane {n} moved or replaced");
            *slot = None;
            intact = false;
        }
    }
    Ok(intact)
}

/// Drain a finite backlog or stay warm until idle. Bad lanes keep their
/// bytes, stop at the first gap and are reported after other lanes drain.
pub fn record(root: &Path, warm: bool) -> Result<Head> {
    let mut owner = Owner::open(root)?.0;
    let mut files = Vec::new();
    let mut damaged = false;
    let dir = lanes::dir(root, false)?;
    for n in 0..LANES {
        let file = lanes::open(&dir, &owner.reg, n, false).and_then(|file| {
            lanes::verify_prefix(&file, &owner.reg, n, owner.pin.positions[n])?;
            Ok(file)
        });
        if file.is_err() {
            damaged = true;
            eprintln!("lane {n} unavailable or consumed prefix changed")
        }
        files.push(file.ok());
    }
    let mut live = if warm && !damaged {
        let live = read(&owner.dir.join(LEASE))?;
        // A capture checking for a previous owner can briefly hold a
        // shared lock. The stream itself is already exclusively owned.
        let deadline = Instant::now() + Duration::from_millis(100);
        loop {
            match live.try_lock() {
                Ok(()) => break,
                Err(TryLockError::WouldBlock) if Instant::now() < deadline => {
                    std::thread::sleep(Duration::from_millis(1));
                }
                Err(e) => return Err(e.into()),
            }
        }
        Some(live)
    } else {
        None
    };
    let mut heartbeat = None;
    let mut last = Instant::now();
    let mut retiring: Option<Instant> = None;
    let mut delay = 2;
    loop {
        if live.is_some() && last.elapsed() >= Duration::from_secs(5) {
            // A capture that saw health already wrote its frame while
            // holding the lane lock. Later captures must stage their data.
            live = None;
            retiring = Some(Instant::now());
            heartbeat = None;
        }
        if heartbeat.is_none_or(|at: Instant| at.elapsed() >= Duration::from_millis(500)) {
            on(root)?;
            if warm && !check_names(root, &owner.reg, &mut files)? {
                live = None;
                damaged = true;
            }
            if let Some(live) = &live {
                live.set_modified(SystemTime::now())?
            }
            heartbeat = Some(Instant::now());
        }
        let mut positions = owner.pin.positions;
        let mut rows = Vec::new();
        let mut busy = false;
        for (n, slot) in files.iter_mut().enumerate() {
            let Some(file) = slot else { continue };
            match pull(file, &mut owner, n, &mut positions[n], &mut rows) {
                Ok(false) => busy = true,
                Ok(true) => (),
                Err(_) => {
                    eprintln!("blocked at lane {n}, byte {}", positions[n].0);
                    *slot = None;
                    live = None;
                    damaged = true
                }
            }
        }
        if positions != owner.pin.positions {
            on(root)?;
            owner = owner.commit(rows, positions)?;
            last = Instant::now();
            delay = 2;
            continue;
        }
        if damaged {
            return Err("inbox needs attention".into());
        }
        if !warm || retiring.is_some() {
            if !busy {
                owner.check_boundary()?;
                return Ok(owner.pin.head);
            }
            if retiring.is_none_or(|at| at.elapsed() >= Duration::from_secs(1)) {
                return Err("lane active, retry drain".into());
            }
        }
        if busy {
            delay = 2;
        }
        std::thread::sleep(Duration::from_millis(delay));
        delay = (delay * 2).min(32);
    }
}
