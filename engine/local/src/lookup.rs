//! One checkout's history, asked for single records. [super::past] keeps it
//! together with the rows that follow from it.
use super::{
    commit, past::{self, made, Each, Open, Past, Subject}, payload::{self, ChangedPayload, Digest, Payloads}, rows::{self, Pair, Trouble},
    Access, Ends, Found, Known, Result, Store, Tip,
};
use itl_engine::{journal::{segments::Group, tail::{self, Groups}, Head, Identity}, Event};
use itl_standard::{apply, Agent, Archive, Decision, Fact, Id, Invocation, Oid, Outcome, Present, Record, Source};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::value::{to_raw_value, RawValue};
use std::{borrow::Cow, cell::Cell, collections::{BTreeMap, HashSet}, fs::File, io::{BufReader, Read}, path::{Path, PathBuf}, rc::Rc};

/// What became of a record. Most questions need no more.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
enum Kind {
    /// Kept as evidence, but it changed nothing.
    #[serde(rename = "-")] Seen,
    #[serde(rename = "x")] Extension,
    #[serde(rename = "c")] Commit,
    #[serde(rename = "s")] Session,
    #[serde(rename = "i")] Start,
    #[serde(rename = "f")] Finish,
    #[serde(rename = "g")] Gap,
    #[serde(rename = "l")] Link,
    #[serde(rename = "w")] Withdrawal,
}

/// The byte where the first delivery's group begins.
#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
struct Place(u64, Kind);

/// How an invocation ended, and whether something about it is missing.
#[derive(Clone, Copy, Debug, Default, Serialize, Deserialize)]
struct State(Option<Outcome>, bool);

/// The offset and the byte where a group ends. The last part says that some
/// of its extensions are repeated or lack their cause, so ask for each.
#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
struct Boundary(u64, u64, bool);

/// Rows hold places and never a second copy of what the journal says.
mod keys {
    use super::{Id, Oid};
    use std::fmt::Write;
    /// Each event needs this a few times, and `format!` would take longer than the lookup.
    pub fn record(id: Id) -> String {
        let mut key = String::with_capacity(33);
        key.push('r');
        write!(key, "{id}").expect("a string takes everything");
        key
    }
    pub fn state(invocation: Id) -> String { format!("i{invocation}") }
    pub fn commit(id: &Oid) -> String { format!("c{id}") }
    pub fn agent(id: Id) -> String { format!("a{id}") }
    pub fn withdrawn(assertion: Id) -> String { format!("w{assertion}") }
    pub fn launch(session: Id) -> String { format!("l{session}") }
    /// The second format's payloads: the byte where each begins, and how far they are known.
    pub fn payload(digest: [u8; 32]) -> String { format!("d{}", itl_engine::digest_hex(digest)) }
    pub const PAYLOADS: &str = "p";
    /// Half of the digest finds it. The rest is compared in the journal.
    pub fn head(sha256: &str) -> Option<String> { Some(format!("h{}", sha256.get(..32)?)) }
}

/// The hook launches of one group: only those arrive together with events of
/// their session. The last one is the current launch of its session.
pub fn hook_launches(group: &[Event<Record>]) -> Vec<(Id, Id)> {
    let (mut starts, mut sessions) = (Vec::new(), Vec::new());
    for row in group {
        match row.input.fact {
            Fact::Started { session, .. } => starts.push((session, row.input.id)),
            Fact::Extension { topic: payload::APPLICATION, cause, .. } if !starts.is_empty() => sessions.push(cause),
            _ => {}
        }
    }
    starts.retain(|(session, _)| sessions.contains(session));
    starts
}

type Changed = BTreeMap<String, Box<RawValue>>;

fn put(rows: &mut Changed, key: String, cell: &impl Serialize) {
    rows.insert(key, to_raw_value(cell).expect("a row always encodes"));
}

fn pairs(rows: Changed) -> Vec<Pair> { rows.into_iter().map(|(key, cell)| (key, Some(cell))).collect() }

impl Subject for Archive {
    const RULE: Self = Archive;
    const ROWS: u32 = 2;
    const RETURNS: bool = true;
    type Beside = Rc<Payloads>;
    type Said = Group<Record>;

    fn identity(stream: &str) -> Identity<'_> { Archive::identity(stream) }

    fn ends(dir: &Path) -> Result<Option<Ends>> {
        Ok(match Found::load(dir, past::stream(dir)?)? { Found::Second(ends) => Some(ends), _ => None })
    }

    fn writer(dir: &Path, lock: File, kept: Option<Lookup>) -> Result<Lookup> { Lookup::adding(Store::under(dir.to_owned(), Some(lock), true)?, kept) }

    fn confirm(open: &mut Lookup) -> Result<()> { open.confirm() }

    fn beside(dir: &Path, ends: Option<&Ends>) -> Result<Rc<Payloads>> {
        Ok(Rc::new(match ends { Some(ends) => Payloads::second(dir, ends)?, None => Payloads::first(dir) }))
    }

    fn after(payloads: &Rc<Payloads>, ends: &Ends) -> Result<Rc<Payloads>> { Ok(Rc::new(payloads.after(ends)?)) }

    fn forget(payloads: &Rc<Payloads>) { payloads.clear() }

    fn said(_: u64, group: Group<Record>) -> rows::Result<Group<Record>> { Ok(group) }

    fn rows(past: &Past<Self>, all: impl FnOnce(&mut Each<Self>) -> rows::Result<()>) -> rows::Result<Vec<Pair>> {
        let mut rows = Changed::new();
        all(&mut |at, group| {
            let (_, mixed) = past.enter(&mut rows, at, &group.events)?;
            end_group(&mut rows, &group.events, &group.head, Boundary(group.head.next, group.end, mixed));
            Ok(())
        })?;
        Ok(pairs(rows))
    }

    /// Where the payloads are that the rows do not know yet. They only arrive with groups. Which one brought them
    /// makes no difference. Some had files of their own before, see [Lookup::adopt].
    fn others(past: &Past<Self>) -> rows::Result<Vec<Pair>> {
        let Some(file) = &past.beside.file else { return Ok(vec![]) };
        let known: Option<u64> = past.cell(keys::PAYLOADS)?;
        if known == Some(file.length) { return Ok(vec![]); }
        if known.is_some_and(|known| known > file.length) { return Err(Trouble::Rows("they go on after the payloads' end".into())); }
        let mut rows = Changed::new();
        for (digest, at) in past.beside.places(&past.stream, known)? { put(&mut rows, keys::payload(digest), &at); }
        if !rows.is_empty() { put(&mut rows, keys::PAYLOADS.into(), &file.length); }
        Ok(pairs(rows))
    }

    fn named(group: &[Event<Record>]) -> Vec<Digest> { payload::named(group).collect() }
}

impl Past<Archive> {
    /// Judge the records of a group that begins at `at`, over the rows that
    /// earlier groups changed. Also returns whether some of its extensions do
    /// not count, see [Boundary].
    fn enter(&self, rows: &mut Changed, at: u64, group: &[Event<Record>]) -> rows::Result<(Vec<Decision>, bool)> {
        let (mut draft, mut mixed) = (Draft { past: self, rows, at, group, new: false, last: Cell::new(None) }, false);
        let decisions = group.iter().map(|Event { input: record, .. }| {
            let decision = apply(&mut draft, record)?;
            let mut counts = false;
            if std::mem::take(&mut draft.new) {
                let kind = match (decision, &record.fact) {
                    (Decision::Opaque, _) => Kind::Extension,
                    (Decision::Applied, fact) => match fact {
                        Fact::Observed { .. } => Kind::Commit,
                        Fact::Session { .. } => Kind::Session,
                        Fact::Started { .. } => Kind::Start,
                        Fact::Finished { .. } => Kind::Finish,
                        Fact::Gap { .. } => Kind::Gap,
                        Fact::Linked { .. } => Kind::Link,
                        Fact::Withdrawn { .. } => Kind::Withdrawal,
                        Fact::Extension { .. } => Kind::Extension,
                    },
                    _ => Kind::Seen,
                };
                put(draft.rows, keys::record(record.id), &Place(at, kind));
                counts = kind == Kind::Extension;
            }
            mixed |= !counts && matches!(record.fact, Fact::Extension { .. });
            Ok(decision)
        }).collect::<rows::Result<_>>()?;
        Ok((decisions, mixed))
    }
}

/// The rows about a group, once those about its records are there.
fn end_group(rows: &mut Changed, group: &[Event<Record>], head: &Head, boundary: Boundary) {
    for (session, launch) in hook_launches(group) { put(rows, keys::launch(session), &launch); }
    put(rows, keys::head(&head.sha256).expect("a full digest"), &boundary);
}

/// The present as of the record that is judged next.
struct Draft<'a> {
    past: &'a Past<Archive>,
    rows: &'a mut Changed,
    at: u64,
    group: &'a [Event<Record>],
    /// The record was not delivered before.
    new: bool,
    /// The last one that somebody asked about. Many in a row name the same cause, and what became of it never changes.
    last: Cell<Option<(Id, Kind)>>,
}

impl Draft<'_> {
    fn cell<T: DeserializeOwned>(&self, key: &str) -> rows::Result<Option<T>> {
        match self.rows.get(key) {
            Some(cell) => past::parse(cell).map(Some),
            None => self.past.cell(key),
        }
    }

    /// The first record of a group for which `pick` has an answer.
    fn find<T>(&self, at: u64, mut pick: impl FnMut(&Record) -> Option<T>) -> rows::Result<T> {
        let found = if at == self.at {
            self.group.iter().find_map(|event| pick(&event.input))
        } else {
            self.past.group(at)?.events.iter().find_map(|event| pick(&event.input))
        };
        found.ok_or_else(|| Trouble::Rows(format!("the group at {at} is another one")))
    }

    fn kind(&self, id: Id) -> rows::Result<Option<Kind>> {
        if let Some((_, kind)) = self.last.get().filter(|(last, _)| *last == id) { return Ok(Some(kind)); }
        let kind = self.cell::<Place>(&keys::record(id))?.map(|Place(_, kind)| kind);
        self.last.set(kind.map(|kind| (id, kind)));
        Ok(kind)
    }
}

impl Present for Draft<'_> {
    type Error = Trouble;

    fn deliver(&mut self, row: &Record) -> rows::Result<Option<Record>> {
        let Some(Place(at, _)) = self.cell(&keys::record(row.id))? else {
            self.new = true;
            return Ok(None);
        };
        self.find(at, |record| (record.id == row.id).then(|| record.clone())).map(Some)
    }

    fn applied(&self, id: Id) -> rows::Result<bool> {
        Ok(self.kind(id)?.is_some_and(|kind| !matches!(kind, Kind::Seen | Kind::Extension)))
    }

    fn parents(&self, commit: &Oid) -> rows::Result<Option<Cow<'_, [Oid]>>> {
        let Some(at) = self.cell(&keys::commit(commit))? else { return Ok(None) };
        self.find(at, |record| parents_in(record, commit)).map(|parents| Some(Cow::Owned(parents)))
    }

    fn agent(&self, id: Id) -> rows::Result<Option<Agent>> {
        let Some(at) = self.cell(&keys::agent(id))? else { return Ok(None) };
        self.find(at, |record| match record.fact { Fact::Session { agent } if agent.id == id => Some(agent), _ => None }).map(Some)
    }

    fn session(&self, id: Id) -> rows::Result<bool> { Ok(self.kind(id)? == Some(Kind::Session)) }

    fn outcome(&self, invocation: Id) -> rows::Result<Option<Option<Outcome>>> {
        if self.kind(invocation)? != Some(Kind::Start) { return Ok(None); }
        Ok(Some(self.cell::<State>(&keys::state(invocation))?.unwrap_or_default().0))
    }

    fn claim(&self, assertion: Id) -> rows::Result<Option<(Source, bool)>> {
        let Some(Place(at, Kind::Link)) = self.cell(&keys::record(assertion))? else { return Ok(None) };
        let source = self.find(at, |record| (record.id == assertion).then_some(record.source))?;
        Ok(Some((source, self.cell::<bool>(&keys::withdrawn(assertion))?.unwrap_or(false))))
    }

    fn accept(&mut self, row: &Record) -> rows::Result<()> {
        match &row.fact {
            // The first record of a commit already says all that later ones can.
            Fact::Observed { commit, .. } => {
                let key = keys::commit(commit);
                if self.cell::<u64>(&key)?.is_none() { put(self.rows, key, &self.at); }
            }
            Fact::Session { agent } => {
                let key = keys::agent(agent.id);
                if self.cell::<u64>(&key)?.is_none() { put(self.rows, key, &self.at); }
            }
            Fact::Finished { invocation, .. } | Fact::Gap { invocation } => {
                let key = keys::state(*invocation);
                let mut state = self.cell::<State>(&key)?.unwrap_or_default();
                match row.fact {
                    Fact::Finished { outcome, .. } => state.0 = Some(outcome),
                    _ => state.1 = true,
                }
                put(self.rows, key, &state);
            }
            Fact::Withdrawn { assertion } => put(self.rows, keys::withdrawn(*assertion), &true),
            Fact::Started { .. } | Fact::Linked { .. } | Fact::Extension { .. } => {}
        }
        Ok(())
    }
}

fn parents_in(record: &Record, id: &Oid) -> Option<Vec<Oid>> {
    match &record.fact { Fact::Observed { commit, parents } if commit == id => Some(parents.clone()), _ => None }
}

/// The history as of one head. A writer keeps all others out until it is
/// dropped or has appended.
pub type Lookup = Open<Archive>;

impl Lookup {
    /// Open the history to add to it. This also finishes a write that was
    /// interrupted.
    pub fn writer(root: &Path) -> Result<Self> { Self::add_to(&super::location(root, true)?, super::BRIEF) }

    /// The same for what cannot be recorded later. It waits longer for others.
    pub fn patient_writer(root: &Path) -> Result<Self> { Self::add_to(&super::location(root, true)?, super::PATIENT) }

    fn adding(store: Store, kept: Option<Self>) -> Result<Self> {
        let Store { dir, lock, access, payloads, .. } = store;
        let Access::Writer { head, ends } = access else { return Err("no writer".into()) };
        Self::on(&dir, lock, head, ends, Rc::new(payloads), kept)
    }

    /// Open the history of a checkout to read it. None if nothing is recorded.
    pub fn reader(root: &Path) -> Result<Option<Self>> {
        let Store { dir, lock, access: Access::Reader(journal), payloads, .. } = Store::live(super::location(root, false)?, super::BRIEF)? else { return Ok(None) };
        let open = Self::read(&dir, lock, journal, Rc::new(payloads))?;
        open.leave_rows();
        Ok(Some(open))
    }

    /// Inspect only the expected stream, without finishing a write or saving new rows.
    pub fn inspect(root: &Path, stream: &str) -> Result<Option<Self>> {
        let dir = super::location(root, false)?;
        if past::stream(&dir)? != stream { return Err("another worktree recorded this history".into()); }
        Self::inspect_dir(dir)
    }

    /// As for inspect, including retained histories whose checkout has gone.
    pub fn registered(root: &Path, stream: &str) -> Result<Option<Self>> {
        Self::inspect_dir(super::provenance::registered(root, stream)?)
    }

    /// Fast check for a projection that already covers this exact group.
    /// Pin under the same read lock as inspect, checking the stream header
    /// and physical end before reusing previously checked rows.
    pub fn unchanged(root: &Path, stream: &str, expected: &Head) -> Result<bool> {
        let dir = super::provenance::registered(root, stream)?;
        let store = Store::open(dir, false, super::BRIEF)?;
        let Access::Reader(journal) = &store.access else { return Ok(false); };
        if journal.head != *expected || expected.next == 0 || journal.length < 64 { return Ok(false); }
        if store.payloads.file.is_some() && journal.goes_on()? { return Err(super::Unfinished.into()); }
        let (header, _) = tail::beginning(Archive::identity(stream), &Archive)?;
        let mut seen = vec![0; header.len()];
        journal.reader().read_exact(&mut seen)?;
        let mut digest = [0; 64];
        journal.reader_at(journal.length - 64).read_exact(&mut digest)?;
        Ok(seen == header && digest == *expected.sha256.as_bytes())
    }

    fn inspect_dir(dir: PathBuf) -> Result<Option<Self>> {
        let store = Store::open(dir, false, super::BRIEF)?;
        let Store { dir, lock, access: Access::Reader(journal), payloads, .. } = store else { return Ok(None) };
        if payloads.file.is_some() && journal.goes_on()? { return Err(super::Unfinished.into()); }
        Ok(Some(Self::read(&dir, lock, journal, Rc::new(payloads))?))
    }

    /// Whether the rows say what follows from the history. Wrong ones are removed.
    pub(super) fn rows_agree(dir: &Path) -> Result<bool> {
        let Store { lock, access: Access::Reader(journal), payloads, .. } = Store::live(dir.to_owned(), super::PATIENT)? else { return Ok(true) };
        let tip = made::<Archive>(dir).join("tip");
        // Where there are none yet, none can be wrong.
        if !tip.exists() { return Ok(true); }
        let agree = match Self::audit(dir, lock, journal, Rc::new(payloads)) {
            Ok((_, differs)) => differs.is_none(),
            Err(Trouble::Rows(_)) => false,
            Err(error) => return Err(error.into()),
        };
        if !agree { let _ = std::fs::remove_file(tip); }
        Ok(agree)
    }

    /// Open a private copy, without its rows. This checks all of it.
    pub fn offline(dir: PathBuf) -> Result<Self> {
        let Store { dir, access, payloads, .. } = Store::lock_copy(dir)?;
        let Access::Reader(journal) = access else { return Err("missing journal".into()) };
        Self::replayed(&dir, journal, Rc::new(payloads))
    }

    /// Judge records and add them as a group to what the next [Self::confirm] writes. If they do not fit, nothing
    /// changes. This handle answers as if they were recorded.
    pub fn prepare(&mut self, records: Vec<Record>) -> Result<Head> {
        if self.lock.is_none() { return Err("read-only store".into()); }
        let past = &self.past;
        let pending = super::group_of(records)?;
        let mut rows = Changed::new();
        let (decisions, mixed) = past.enter(&mut rows, past.end, &pending)?;
        if !decisions.into_iter().all(super::sound) {
            return Err("conflicting or unsupported observation".into());
        }
        let frame = self.frame(&pending)?;
        end_group(&mut rows, &pending, &frame.1, Boundary(frame.1.next, past.end + frame.0.len() as u64, mixed));
        let confirmed = self.ends.as_ref().map_or(0, |ends| ends.payloads);
        let place = confirmed + self.ready.iter().map(|ready| ready.payloads.len() as u64).sum::<u64>();
        let (payloads, places) = past.beside.take(&pending, place, |digest| match past.cell(&keys::payload(digest))? {
            // One that waits to be written too.
            Some(at) if at >= confirmed => Ok(true),
            place => past.beside.sound(place, digest),
        })?;
        for (digest, at) in places { put(&mut rows, keys::payload(digest), &at); }
        if !payloads.is_empty() { put(&mut rows, keys::PAYLOADS.into(), &(place + payloads.len() as u64)); }
        let head = frame.1.clone();
        self.add(pending, frame, payloads, pairs(rows));
        Ok(head)
    }

    /// Move payloads that still have files of their own to the file for all of them. The files stay.
    pub(super) fn adopt(&mut self, digests: &[Digest]) -> Result<()> {
        let (past, Some(ends)) = (&self.past, &self.ends) else { return Err("this history has no file for all payloads".into()) };
        let (mut bytes, mut rows) = (Vec::new(), Changed::new());
        for digest in digests {
            let key = keys::payload(*digest);
            if past.cell::<u64>(&key)?.is_some() { continue; }
            put(&mut rows, key, &(ends.payloads + bytes.len() as u64));
            bytes.extend(tail::sealed(&payload::load(&past.dir, *digest)?)?);
        }
        if rows.is_empty() { return Ok(()); }
        let ends = ends.commit(&past.dir, &[], &[&bytes], &past.head)?;
        put(&mut rows, keys::PAYLOADS.into(), &ends.payloads);
        self.past.beside = Archive::beside(&self.past.dir, Some(&ends))?;
        self.ends = Some(ends);
        self.past.learn(pairs(rows));
        self.settle();
        Ok(())
    }

    /// Write all groups that are prepared. Drop the handle if this fails, since the next writer has to look what is there.
    pub fn confirm(&mut self) -> Result<()> {
        if self.ends.is_some() { return self.write(); }
        self.check()?;
        let ready = std::mem::take(&mut self.ready);
        let (Some(last), Some(lock), dir) = (ready.last(), &self.lock, &self.past.dir) else { return Ok(()) };
        for past::Ready { from, before, group, frame, .. } in &ready {
            // The first group brings the file with it.
            if before.next == 0 { super::begin(dir, &self.past.stream)?; }
            commit(dir, lock, &Tip { head: before.clone(), pending: group.events.clone() }, *from, frame, &group.head)?;
        }
        self.written(last.group.head.clone())
    }

    pub fn count(&self) -> u64 { self.past.head.next }

    /// None before the first group.
    pub fn head(&self) -> Option<&Head> { (self.past.head.next > 0).then_some(&self.past.head) }

    fn place(&self, id: Id) -> rows::Result<Option<Place>> { self.past.cell(&keys::record(id)) }

    fn state(&self, id: Id) -> rows::Result<State> { Ok(self.past.cell(&keys::state(id))?.unwrap_or_default()) }

    /// Find the first record of a group for which `pick` has an answer.
    fn find<T>(&self, at: u64, pick: impl FnMut(&Record) -> Option<T>) -> rows::Result<T> {
        Draft { past: &self.past, rows: &mut Changed::new(), at: u64::MAX, group: &[], new: false, last: Cell::new(None) }.find(at, pick)
    }

    /// The launch that a session's hooks reported last.
    pub fn launch(&self, session: Id) -> Result<Option<Id>> { Ok(self.past.cell(&keys::launch(session))?) }

    /// The offset of a record, and the head of the group that brought it.
    pub fn position(&self, id: Id) -> Result<Option<(u64, Head)>> {
        let Some(Place(at, _)) = self.place(id)? else { return Ok(None) };
        let group = self.past.group(at)?;
        let n = group.events.iter().position(|event| event.input.id == id)
            .ok_or_else(|| Trouble::Rows(format!("the group at {at} is another one")))?;
        Ok(Some((group.first + n as u64, group.head.clone())))
    }

    fn boundary(&self, sha256: &str) -> Result<Option<(Head, Boundary)>> {
        let Some(key) = keys::head(sha256) else { return Ok(None) };
        let Some(found) = self.past.cell::<Boundary>(&key)? else { return Ok(None) };
        let journal = self.past.journal.as_ref().ok_or("no journal")?;
        let mut digest = String::new();
        journal.reader_at(found.1.saturating_sub(64)).take(64).read_to_string(&mut digest)?;
        Ok((digest == sha256).then_some((Head { next: found.0, sha256: digest }, found)))
    }

    /// The full head of a recorded group, by its digest.
    pub fn revision(&self, sha256: &str) -> Result<Option<Head>> { Ok(self.boundary(sha256)?.map(|(head, _)| head)) }

    /// Resume before a record's group, so a window can start inside a batch.
    /// None means the first group. An unknown record cannot select the start.
    pub fn before_group(&self, id: Id) -> Result<Option<Head>> {
        let Place(at, _) = self.place(id)?.ok_or("unknown record")?;
        let group = self.past.group(at)?;
        if group.first == 0 { return Ok(None); }
        let parent = self.revision(&group.parent)?.filter(|head| head.next == group.first)
            .ok_or("unknown parent group")?;
        Ok(Some(parent))
    }

    /// The groups after a head, or all of them. Each gets the checks of a full read.
    pub fn groups(&self, after: Option<&Head>) -> Result<impl Iterator<Item = Result<Added>> + '_> {
        let (id, journal) = (Archive::identity(&self.past.stream), self.past.journal.as_ref().ok_or("no recorded history")?);
        let groups = match after {
            None => Groups::all(id, Archive, BufReader::new(journal.reader_at(0)))?,
            Some(head) => {
                let (_, Boundary(_, end, _)) = self.boundary(&head.sha256)?.ok_or("unknown journal revision")?;
                Groups::after(head.clone(), end, Archive, BufReader::new(journal.reader_at(end)))
            }
        };
        let mut left = self.past.head.next - after.map_or(0, |head| head.next);
        Ok(groups.take_while(move |group| {
            let more = left > 0;
            if let Ok(group) = group { left = left.saturating_sub(group.events.len() as u64); }
            more
        }).map(|group| self.added(group?)))
    }

    /// The attachments that one group brought.
    fn added(&self, group: Group<Record>) -> Result<Added> {
        let (_, Boundary(_, end, mixed)) = self.boundary(&group.head.sha256)?.ok_or_else(|| Trouble::Rows("a group is missing".into()))?;
        if end != group.end { return Err(Trouble::Rows("a group ends elsewhere".into()).into()); }
        let mut attachments = Vec::new();
        let mut assertions = Vec::new();
        let mut ids = HashSet::new();
        for (offset, Event { input: record, .. }) in (group.first..).zip(&group.events) {
            // The session assertion and its correction are standard facts.
            // Deliver only applied occurrences at their original positions.
            if matches!(record.fact, Fact::Linked { .. } | Fact::Withdrawn { .. })
                && matches!(self.place(record.id)?, Some(Place(_, Kind::Link | Kind::Withdrawal)))
                && self.position(record.id)?.is_some_and(|(at, _)| at == offset) {
                assertions.push((offset, record.clone()));
            }
            let Fact::Extension { topic, cause, sha256 } = record.fact else { continue };
            // Only the first delivery counts, and only if its cause was there.
            if mixed {
                let first = ids.insert(record.id) && self.position(record.id)?.is_some_and(|(at, _)| at == offset);
                if !first || !self.place(record.id)?.is_some_and(|Place(_, kind)| kind == Kind::Extension) { continue; }
            }
            attachments.push(Attachment { offset, topic, id: record.id, cause, sha256 });
        }
        Ok(Added { head: group.head, attachments, assertions })
    }

    /// One attachment by its ID, if it counts.
    pub fn attachment(&self, id: Id) -> Result<Option<Attachment>> {
        if !self.place(id)?.is_some_and(|Place(_, kind)| kind == Kind::Extension) { return Ok(None); }
        let (Some((offset, _)), Some(record)) = (self.position(id)?, self.record(id)?) else { return Ok(None) };
        let Fact::Extension { topic, cause, sha256 } = record.fact else { return Ok(None) };
        Ok(Some(Attachment { offset, topic, id, cause, sha256 }))
    }
}

/// A record that names a private payload.
#[derive(Clone, Debug, PartialEq)]
pub struct Attachment { pub offset: u64, pub topic: u32, pub id: Id, pub cause: Id, pub sha256: [u8; 32] }

/// One group after a head that the caller knows.
#[derive(Clone, Debug, PartialEq)]
pub struct Added { pub head: Head, pub attachments: Vec<Attachment>, pub assertions: Vec<(u64, Record)> }

impl Known for Lookup {
    fn path(&self) -> &Path { &self.past.dir }

    fn writable(&self) -> bool { self.lock.is_some() }

    fn knows(&self, id: Id) -> Result<bool> { Ok(self.place(id)?.is_some()) }

    fn record(&self, id: Id) -> Result<Option<Record>> {
        let Some(Place(at, _)) = self.place(id)? else { return Ok(None) };
        Ok(Some(self.find(at, |record| (record.id == id).then(|| record.clone()))?))
    }

    fn session(&self, id: Id) -> Result<Option<Agent>> {
        let Some(Place(at, Kind::Session)) = self.place(id)? else { return Ok(None) };
        Ok(Some(self.find(at, |record| match record.fact { Fact::Session { agent } if record.id == id => Some(agent), _ => None })?))
    }

    fn parents(&self, commit: &Oid) -> Result<Option<Vec<Oid>>> {
        let Some(at) = self.past.cell(&keys::commit(commit))? else { return Ok(None) };
        Ok(Some(self.find(at, |record| parents_in(record, commit))?))
    }

    fn invocation(&self, id: Id) -> Result<Option<Invocation>> {
        let Some(Place(at, Kind::Start)) = self.place(id)? else { return Ok(None) };
        let State(outcome, gap) = self.state(id)?;
        Ok(Some(self.find(at, |record| match &record.fact {
            Fact::Started { session, at_ms, base, instructions } if record.id == id => Some(Invocation {
                id, session: *session, at_ms: *at_ms, base: base.clone(), instructions: *instructions, outcome, gap,
            }),
            _ => None,
        })?))
    }

    fn payload(&self, digest: [u8; 32]) -> Result<Vec<u8>> {
        let payloads = &self.past.beside;
        if let Some(bytes) = payloads.staged(digest) { return Ok(bytes); }
        // The first format has a file for each. Rows about others can be left from a change of the format.
        let place = || if payloads.file.is_some() { self.past.cell(&keys::payload(digest)) } else { Ok(None) };
        match (payloads.load_from(place()?, digest), &self.past.journal) {
            (Err(error), Some(journal)) if payloads.file.is_some() && error.is::<ChangedPayload>() => {
                self.past.mend(journal.clone(), error.to_string())?;
                payloads.load_from(place()?, digest)
            }
            (found, _) => found,
        }
    }

    fn stage_attachment(&self, topic: u32, bytes: Vec<u8>) -> Result<impl Fn(Id, Id) -> Record + use<>> {
        if !self.writable() { return Err("read-only store".into()); }
        self.past.beside.stage(topic, bytes)
    }

    fn append_with_head(mut self, records: Vec<Record>) -> Result<Head> {
        let head = self.prepare(records)?;
        self.confirm()?;
        self.without_lock().upkeep();
        Ok(head)
    }
}

#[cfg(test)]
pub(crate) mod tests;
