//! Agent sessions as the client's own hooks report them. A hook puts one event into a queue and is done.
//! The queue goes into the history when a session starts, after each turn, and when it gets long.
//!
//! So a tool call never waits for the disk or for another writer, see "The queue for agents" in
//! engine/local/README.md.
mod agy;
#[cfg(all(feature = "inbox-lab", target_os = "linux"))]
pub(crate) mod lab;
mod caller;
mod claude;
mod codex;
pub(crate) use caller::{asker, caller, Asker, Caller};
pub(super) use caller::caller_process;

use super::{identity, stage, unpack, visit, Event, Events};
use crate::{observed, Result};
use itl_adapters::{git, Commit};
use itl_engine::{journal, sha256};
use itl_local::{agents::{checkout, Place, Queue, Switch}, fresh, hook_launches, Known, Lookup, Store, APPLICATION};
use itl_standard::{Agent, Archive, Fact, Id, Invocation, Record, Source, View};
use serde::{de::{DeserializeOwned, MapAccess, Visitor}, Deserialize, Deserializer, Serialize};
use serde_json::{value::RawValue, Map, Value};
use std::{
    collections::{HashMap, HashSet}, env, ffi::OsStr, fmt, fs, hash::Hash, io::{self, Read, Write}, path::{Path, PathBuf},
    time::{SystemTime, UNIX_EPOCH},
};

/// A program whose hooks itl reads. What differs between them is in here and in the file of each.
pub(crate) struct Client {
    /// Its command, and its name in `itl hook NAME`.
    pub name: &'static str,
    pub title: &'static str,
    pub source: &'static str,
    /// Each hook that itl asks for, and what its call means.
    pub hooks: &'static [(&'static str, &'static str)],
    /// The first version that has all of them.
    pub oldest: [u32; 3],
    kind: itl_standard::Client,
    start: Start,
    /// The conversation that a call belongs to.
    conversation: fn(&Call) -> Option<String>,
    read: fn(&Call) -> Option<Report>,
    /// What a command that it starts finds in its variables: the conversation, and the tool call if they name it.
    inside: fn() -> Option<(String, Option<String>)>,
}

/// Who knows the folder that a conversation belongs to.
enum Start {
    /// The process that the client starts. So the message of a project that is off stays unread.
    Process(fn() -> Option<PathBuf>),
    Message(fn(&Call) -> Option<PathBuf>),
}

pub(crate) static CLIENTS: [Client; 3] = [claude::CLIENT, codex::CLIENT, agy::CLIENT];

/// The client behind an event, if a hook reported it.
pub(crate) fn client(source: &str) -> Option<&'static Client> { CLIENTS.iter().find(|client| client.source == source) }

impl Client {
    fn kind(&self, hook: &str) -> Option<&'static str> {
        self.hooks.iter().find(|(name, _)| *name == hook).map(|(_, kind)| *kind)
    }

    fn reports(&self, kind: &str) -> bool { self.hooks.iter().any(|(_, one)| *one == kind) }

    /// The participant in one of its conversations.
    fn agent(&self, session: Id) -> Agent { Agent { id: handle(&["agent", &session.to_string()]), client: self.kind } }
}

/// The client whose conversation a session is. Without one it holds only what itl run recorded.
pub(crate) fn conversation(session: Id, agent: Agent) -> Option<&'static Client> {
    CLIENTS.iter().find(|client| client.kind == agent.client && client.agent(session) == agent)
}

/// A command can still be running, or its outcome can be lost. Identify the
/// client's own launches at the requested boundary without opening any payload.
pub(crate) fn kinds<'a>(view: &'a View, history: &'a journal::History<Archive>, through: u64)
    -> impl Fn(&Invocation) -> Option<itl_standard::Client> + 'a
{
    let agents = std::cell::LazyCell::new(move ||
        launches(history, through).map(|(_, id)| id).collect::<HashSet<_>>());
    move |row| {
        let agent = view.session(row.session)?;
        if agent.client == itl_standard::Client::Other { return None; }
        if conversation(row.session, agent).is_some() && !agents.contains(&row.id) { return None; }
        Some(agent.client)
    }
}

/// Whether a program is an agent, which has a session of its own.
pub(crate) fn is_agent(program: &OsStr) -> bool {
    Path::new(program).file_name().is_some_and(|name| CLIENTS.iter().any(|client| name == client.name))
}

/// The first readers of a queue took every session in it for one of Claude Code. They leave this format alone.
const FORMAT: u32 = 2;
/// So many waiting events are written even in the middle of a turn.
const FULL: usize = 200;
/// If they cannot be written, the queue ends here.
const MOST: usize = 50 * FULL;
/// Tool output can be long, and it is part of what a hook receives.
const LIMIT: u64 = 64 * 1024 * 1024;
/// With one of these the client's own work on a prompt is over.
const ENDS: [&str; 4] = ["TurnStopped", "TurnFailed", "TurnInterrupted", "SessionEnded"];
/// Stands for an event that never got into its place in the queue.
const LOST: &str = "EventLost";
/// The settings give a hook five seconds. What is not a whole event long after that never will be.
const LATE_MS: u64 = 10_000;

/// A private handle for something the client named. The same name gives the same handle in every
/// checkout, and nobody can read the name from it.
fn handle(parts: &[&str]) -> Id {
    let hash = sha256([&["itl-hook/v1"], parts].concat().join("\0").as_bytes());
    Id(u128::from_be_bytes(hash[..16].try_into().unwrap()))
}

/// The session that stands for one conversation, however often it is resumed.
pub(crate) fn session(client: &str, conversation: &str) -> Id { handle(&["session", client, conversation]) }

/// A private handle for something that the client named within this conversation.
fn scoped(session: Id, what: &str, id: &str) -> Id { handle(&[what, &session.to_string(), id]) }

fn within(session: Id, what: &str, id: &str) -> String { scoped(session, what, id).to_string() }

pub(crate) fn agent_handle(session: Id, id: &str) -> Id { scoped(session, "agent", id) }

/// The fields of one call. Each is read on its own, so that a field of an unexpected type costs only itself.
struct Call<'a> {
    fields: HashMap<String, &'a RawValue>,
    /// If the message breaks off, these are the fields before that.
    whole: bool,
}

impl<'a> Visitor<'a> for &mut Call<'a> {
    type Value = ();
    fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result { f.write_str("an object") }
    fn visit_map<A: MapAccess<'a>>(self, mut map: A) -> std::result::Result<(), A::Error> {
        while let Some((name, value)) = map.next_entry()? { self.fields.insert(name, value); }
        Ok(())
    }
}

impl<'a> Call<'a> {
    fn of(json: &'a [u8]) -> Self {
        let mut call = Self { fields: HashMap::new(), whole: false };
        let mut json = serde_json::Deserializer::from_slice(json);
        call.whole = json.deserialize_map(&mut call).and_then(|()| json.end()).is_ok();
        call
    }

    fn get<T: DeserializeOwned>(&self, name: &str) -> Option<T> {
        serde_json::from_str(self.fields.get(name)?.get()).ok()
    }

    fn text(&self, name: &str) -> Option<String> { self.get(name).filter(|text: &String| !text.is_empty()) }

    /// One of the known words, never the client's own text.
    fn word(&self, name: &str, known: &[&'static str]) -> &'static str {
        let text = self.text(name);
        known.iter().find(|word| Some(**word) == text.as_deref()).copied().unwrap_or("unknown")
    }

    /// The fields of an object inside. It can be large, or not an object at all.
    fn inside(&self, name: &str) -> Self {
        Self::of(self.fields.get(name).copied().map_or(&[], |raw| raw.get().as_bytes()))
    }
}

/// One hook call, reduced to what itl keeps.
struct Report {
    session: Id,
    kind: &'static str,
    /// Names the occurrence if the client did. A call without one gets a fresh name.
    key: Option<String>,
    data: Map<String, Value>,
}

impl Report {
    fn new(client: &Client, call: &Call, kind: &'static str) -> Option<Self> {
        Some(Self { session: session(client.name, &(client.conversation)(call)?), kind, key: None, data: Map::new() })
    }

    fn set(&mut self, field: &str, value: &str) { self.data.insert(field.into(), value.into()); }

    fn within(&self, what: &str, id: &str) -> String { within(self.session, what, id) }

    /// One end of a tool call. Both ends carry its ID, and two deliveries of one end count once.
    fn tool(mut self, id: Option<String>, category: &str, status: &str) -> Self {
        self.set("tool", category);
        let end = if self.kind == "ToolStarted" { "start" } else { "finish" };
        if end == "finish" { self.set("status", status); }
        self.key = id.map(|id| format!("{}/{end}", self.within("call", &id)));
        self
    }
}

/// A queued event. Another version of itl can be the one that writes it.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Queued {
    format: u32,
    session: Id,
    at_ms: u64,
    /// The commit that was checked out when a session started, then its parents.
    head: Vec<String>,
    event: Event,
}

impl Queued {
    fn new(client: &Client, report: Report, at_ms: u64, head: Option<Commit>) -> Result<Self> {
        let Report { session, kind, key, mut data } = report;
        // Which itl took the call. A session can outlast several updates.
        let (commit, rest) = env!("ITL_SOURCE").split_once(',').unwrap_or((env!("ITL_SOURCE"), ""));
        data.insert("build".into(), format!("{commit}{}", if rest.contains("changes") { "+" } else { "" }).into());
        let event = Event {
            source: client.source.into(), key: key.map_or_else(|| Ok(fresh()?.to_string()), Ok::<_, Box<dyn std::error::Error>>)?,
            kind: kind.into(), version: 1, occurred: Some(crate::sessions::timestamp(at_ms)), inputs: vec![], data,
        };
        let head = head.map_or(vec![], |head| [vec![head.id], head.parents].concat());
        Ok(Self { format: FORMAT, session, at_ms, head, event })
    }
}

/// Take one call from a client. It must never stop, delay or change the agent's work, so it says
/// nothing and always succeeds. `itl agents` shows what has arrived.
pub(crate) fn receive(name: &str) {
    let mut input = io::stdin().lock();
    let _ = observe(name, &mut input);
    // Let the client finish its write, whatever became of it.
    let _ = io::copy(&mut input, &mut io::sink());
}

/// The project that a call belongs to and what it reports, if recording is on there. The event of a message
/// that breaks off is lost, but its first fields still say whose it was.
fn accept(client: &Client, input: impl Read) -> Option<(PathBuf, Report)> {
    let on = |start: PathBuf| {
        let (root, git) = checkout(start.is_absolute().then_some(&start)?).ok()?;
        Switch::of(&root, &git).ok()?.is_on().then_some(root)
    };
    let known = match client.start { Start::Process(start) => Some(on(start()?)?), Start::Message(_) => None };
    let mut json = Vec::new();
    let _ = input.take(LIMIT).read_to_end(&mut json);
    let call = Call::of(&json);
    let root = match client.start { Start::Message(start) => on(start(&call)?)?, Start::Process(_) => known? };
    let report = if call.whole { (client.read)(&call)? } else { Report::new(client, &call, LOST)? };
    Some((root, report))
}

/// The user can leave one session out. A program that works for everybody belongs to none.
pub(crate) fn switched_off() -> bool { env::var_os("ITL_HOOKS").is_some_and(|value| value == "off") }

/// A run with a recorder of its own is left out too. It is recorded once, not twice.
pub(crate) fn left_out() -> bool {
    switched_off() || ["ITL_EVENT_NATIVE", "ITL_EVENT_INPUT"].iter().any(|name| env::var_os(name).is_some())
}

fn observe(name: &str, input: impl Read) -> Result<()> {
    let Some(client) = CLIENTS.iter().find(|client| client.name == name && !left_out()) else { return Ok(()) };
    let Some((root, report)) = accept(client, input) else { return Ok(()) };
    let queue = Queue::of(&root)?;
    // Whatever keeps the event from its place, a full disk or a client that ends its hook, the place stays.
    let (path, mut place) = queue.place(&format!("{}-{}", client.name, report.session))?;
    let count = queue.count_up_to(MOST + 1)?;
    if count > MOST { queue.give_up(&path)?; }
    if report.kind == LOST { return Ok(()); }
    let at_ms = now()?;
    let starts = report.kind == "SessionStarted";
    // Others still wait for a subagent that stops.
    let pause = starts || !report.data.contains_key("agent")
        && ENDS.contains(&report.kind);
    if count <= MOST {
        let head = if starts { git::resolve(&root, "HEAD").ok() } else { None };
        place.write_all(&serde_json::to_vec(&Queued::new(client, report, at_ms, head)?)?)?;
    }
    // While writing fails, not every call may try it again. The agent waits for each try.
    if pause || count % FULL == 0 { write(&root)?; }
    Ok(())
}

fn now() -> Result<u64> { Ok(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis().try_into()?) }

/// Whether no hook can still be writing here. One that is at work took its place a moment ago. A place far in
/// the future only means that the clock was set back.
fn late(file: &Path) -> bool {
    Place::of(file).is_none_or(|place| place.lost || now().is_ok_and(|now| now.abs_diff(place.at_ms) >= LATE_MS))
}

/// A file of the queue: a place that a hook can still fill, or an event, which can be word of a lost one.
enum Slot { Writing(Id), Ready(Queued) }

/// What this version can read of a file. If that is nothing, the file stays where it is.
fn slot(file: &Path) -> Option<Slot> {
    match serde_json::from_slice::<Queued>(&crate::capture::read_file(file).ok()?) {
        Ok(queued) => (matches!(queued.format, 1 | FORMAT) && client(&queued.event.source).is_some()
            && queued.event.valid_identity()).then_some(Slot::Ready(queued)),
        Err(error) if error.is_eof() => {
            let Place { at_ms, id, owner, .. } = Place::of(file)?;
            let (name, session) = owner.split_once('-')?;
            let client = CLIENTS.iter().find(|client| client.name == name)?;
            let session = session.parse().ok()?;
            if !late(file) { return Some(Slot::Writing(session)); }
            let report = Report { session, kind: LOST, key: Some(id.into()), data: Map::new() };
            Queued::new(client, report, at_ms, None).ok().map(Slot::Ready)
        }
        Err(_) => None,
    }
}

/// The events to write, in their order. Those of a session wait while an earlier hook of it is still writing.
/// Otherwise a result could pass its call, or a resume the losses before it.
fn ready(files: Vec<PathBuf>) -> impl Iterator<Item = (PathBuf, Queued)> {
    let mut blocked = HashSet::new();
    files.into_iter().filter_map(move |file| match slot(&file)? {
        Slot::Writing(session) => { blocked.insert(session); None }
        Slot::Ready(event) => (!blocked.contains(&event.session)).then_some((file, event)),
    })
}

/// Let a view of this checkout include what still waits. If that cannot be written now, the view shows
/// the history as it is.
pub(crate) fn catch_up(root: &Path) { let _ = write(root); }

/// Move the queue into the history.
pub(crate) fn write(root: &Path) -> Result<()> {
    let queue = Queue::of(root)?;
    // One readable event is enough to open the history.
    while ready(queue.files()?).next().is_some() {
        let store = Lookup::writer(root)?;
        // Look again. Another process may have written them while this one waited for its turn.
        flush(store, ready(queue.files()?).take(4 * FULL))?;
    }
    Ok(())
}

/// Seal just this session through the tool start, or the session start if
/// the client names no call. A missing or blocked start leaves the queue alone.
pub(super) fn through_start(root: &Path, client: &str, session: Id, call: Option<Id>) -> Result<()> {
    let queue = Queue::of(root)?;
    if queue.count_up_to(1)? == 0 { return Ok(()); }
    let store = Lookup::writer(root)?;
    match call {
        Some(id) if store.knows(id)? => return Ok(()),
        None if store.launch(session)?.is_some() => return Ok(()),
        _ => (),
    }
    // An unrelated backlog must neither exhaust this caller's allowance nor
    // make us decode other sessions. Include unfinished slots in the prefix.
    let owner = format!("{client}-{session}");
    let files = queue.files()?.into_iter().filter(|file| Place::of(file).is_some_and(|place| place.owner == owner))
        .take(4 * FULL).collect();
    let mut batch = Vec::new();
    for (file, queued) in ready(files) {
        if queued.session != session { break; }
        let last = match call { Some(id) => queued.event.id()? == id, None => queued.event.kind == "SessionStarted" };
        batch.push((file, queued));
        if last { return flush(store, batch.into_iter()); }
    }
    Ok(())
}

fn flush(store: Lookup, batch: impl Iterator<Item = (PathBuf, Queued)>) -> Result<()> {
    let (files, queued): (Vec<_>, Vec<_>) = batch.unzip();
    let rows = records(&store, queued)?;
    if !rows.is_empty() { store.append_with_head(rows)?; }
    for file in files {
        match fs::remove_file(file) {
            Err(e) if e.kind() != io::ErrorKind::NotFound => return Err(e.into()),
            _ => {}
        }
    }
    Ok(())
}

/// Write the queue as the end of a turn does, but say what is left of it and why.
pub(crate) fn unwritten(root: &Path) -> Result<Option<String>> {
    let result = write(root);
    let queue = Queue::of(root)?;
    let (files, dir) = (queue.files()?, queue.path().display());
    Ok(match result {
        // A sandbox can forbid it here, and the next hook succeeds.
        Err(error) => {
            let lost: Vec<_> = files.iter().filter_map(|file| match slot(file)? {
                Slot::Ready(event) if event.event.kind == LOST => Some(event.at_ms),
                _ => None,
            }).collect();
            let mut lines = vec![format!("The history cannot be written ({error})")];
            let wait = files.len() - lost.len();
            if wait > 0 { lines.push(format!("Events that wait for it: {wait} in {dir}")); }
            if let Some(first) = lost.first() {
                lines.push(format!("Some events were lost, the first at {}", crate::sessions::timestamp(*first)));
            }
            Some(lines.join("\n  "))
        }
        // Others can arrive at any moment and are fine.
        Ok(()) => {
            let unread = files.iter().filter(|file| late(file) && slot(file).is_none() && file.exists()).count();
            (unread > 0).then(|| format!("Events damaged or from a newer itl: {unread} in {dir}"))
        }
    })
}

/// The hook launches of each session, in order. A single queue flush can contain several of one session.
fn launches(history: &journal::History<Archive>, through: u64) -> impl Iterator<Item = (Id, Id)> + '_ {
    history.groups().take_while(move |(_, group)| group.head().next <= through).flat_map(|(group, _)| hook_launches(group))
}

/// A tool result can arrive after its conversation was resumed. It belongs to the launch that started
/// the call. Returns that launch for each earlier start that one of these results names.
fn owners(store: &Lookup, queued: &[Queued]) -> Result<HashMap<Id, Id>> {
    // The results of one batch can reach hundreds of packs. Go through them one at a time.
    let mut packs = HashMap::<_, Vec<_>>::new();
    for Queued { session, event, .. } in queued {
        let Some(call) = event.key.strip_suffix("/finish") else { continue };
        let start = identity(&event.source, &format!("{call}/start"));
        if let Some(Fact::Extension { cause, sha256, .. }) = store.record(start)?.map(|row| row.fact) {
            if cause == *session { packs.entry(sha256).or_default().push(start); }
        }
    }
    let mut owners = HashMap::new();
    for (sha256, starts) in packs {
        // If a pack is missing, its results stay without a start. They must not hold up the rest.
        let Ok(pack) = unpack(store, sha256) else { continue };
        owners.extend(starts.into_iter().filter_map(|start| Some((start, *pack.get(&start)?.event.inputs.first()?))));
    }
    Ok(owners)
}

/// The records for some queued events. They depend only on the history so far and on these events, so
/// events that were written before, but not yet taken off the queue, add nothing.
fn records(store: &Lookup, queued: Vec<Queued>) -> Result<Vec<Record>> {
    let mut rows = Vec::new();
    let mut seen = HashSet::new();
    // Those of this batch. The history knows the others.
    let mut launches = HashMap::new();
    let mut gaps = HashSet::new();
    let mut owners = owners(store, &queued)?;
    let mut sessions = HashMap::<Id, (usize, Vec<Event>)>::new();
    for (position, Queued { session, at_ms, head, mut event, .. }) in queued.into_iter().enumerate() {
        let id = event.id()?;
        if store.knows(id)? || !seen.insert(id) { continue; }
        let starts = event.kind == "SessionStarted";
        let latest = match launches.get(&session) { Some(&launch) => Some(launch), None => store.launch(session)? };
        // Someone closed a session that was never recorded. Its end alone is not worth a session.
        if latest.is_none() && event.kind == "SessionEnded" { continue; }
        // Each start of the client is a launch of its own within the same session.
        let launch = match latest.filter(|_| !starts) {
            Some(launch) => launch,
            None => {
                if latest.is_none() && store.session(session)?.is_none() {
                    let agent = client(&event.source).ok_or("unknown client")?.agent(session);
                    rows.push(Record::new(session, Source::Harness, Fact::Session { agent }));
                }
                let base = head.split_first().and_then(|(id, parents)|
                    observed(store, &mut rows, Commit { id: id.clone(), parents: parents.to_vec() }, Source::Git).ok());
                let launch = handle(&["launch", &session.to_string(), &event.key]);
                rows.push(Record::new(launch, Source::Harness, Fact::Started { session, at_ms, base, instructions: None }));
                launch
            }
        };
        // Recording was switched on during the session, or its start never arrived, or this event did not.
        if (latest.is_none() && !starts || event.kind == LOST) && gaps.insert(launch)
            && !store.invocation(launch)?.is_some_and(|step| step.gap) {
            rows.push(Record::new(fresh()?, Source::Harness, Fact::Gap { invocation: launch }));
        }
        launches.insert(session, launch);
        event.inputs = vec![launch];
        if event.kind == "ToolStarted" {
            owners.insert(id, launch);
        } else if let Some(call) = event.key.strip_suffix("/finish") {
            let start = identity(&event.source, &format!("{call}/start"));
            if let Some(&owner) = owners.get(&start) { event.inputs = vec![owner, start]; }
        }
        let (last, events) = sessions.entry(session).or_default();
        *last = position;
        events.push(event);
    }
    // Keep each session's payload together, but order the packs by their last event.
    // Status takes the client's time from the last pack, even for an interleaving like A, B, A.
    let mut sessions: Vec<_> = sessions.into_iter().collect();
    sessions.sort_unstable_by_key(|(_, (last, _))| *last);
    for (session, (_, events)) in sessions { stage(store, session, None, &Events::of(events)?, &mut rows)?; }
    Ok(rows)
}

/// What the hooks reported about one launch, in numbers.
#[derive(Clone, Default, Serialize)]
pub(crate) struct Activity {
    pub client: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    prompts: Option<usize>,
    /// How often it started to work, from a client that does not report prompts.
    #[serde(skip_serializing_if = "Option::is_none")]
    turns: Option<usize>,
    tools: usize,
    failed: usize,
    /// Calls that have not finished, or whose result the client did not report.
    unknown: usize,
    subagents: usize,
    compactions: usize,
    /// At least so many events never got here.
    pub lost: usize,
    ended: bool,
    /// The time of its last event.
    last: String,
}

impl Activity {
    /// A whole conversation, from its launches in their order.
    pub fn total<'a>(launches: impl Iterator<Item = &'a Self>) -> Option<Self> {
        let both = |a: Option<usize>, b: Option<usize>| a.map_or(b, |a| Some(a + b.unwrap_or(0)));
        launches.cloned().reduce(|all, one| Self {
            prompts: both(all.prompts, one.prompts), turns: both(all.turns, one.turns), tools: all.tools + one.tools,
            failed: all.failed + one.failed, unknown: all.unknown + one.unknown,
            subagents: all.subagents + one.subagents, compactions: all.compactions + one.compactions,
            lost: all.lost + one.lost, ..one
        })
    }
}

impl fmt::Display for Activity {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        let count = |n: usize, one: &str| format!("{n} {one}{}", if n == 1 { "" } else { "s" });
        for (n, one) in [(self.prompts, "prompt"), (self.turns, "turn")] {
            if let Some(n) = n { write!(f, "{}, ", count(n, one))?; }
        }
        write!(f, "{}", count(self.tools, "tool call"))?;
        let doubts: Vec<_> = [(self.failed, "failed"), (self.unknown, "without a result")].iter()
            .filter(|(n, _)| *n > 0).map(|(n, what)| format!("{n} {what}")).collect();
        if !doubts.is_empty() { write!(f, " ({})", doubts.join(", "))?; }
        if self.subagents > 0 { write!(f, ", {}", count(self.subagents, "subagent"))?; }
        if self.compactions > 0 { write!(f, ", {}", count(self.compactions, "compaction"))?; }
        if self.ended { f.write_str(", ended") } else { write!(f, ", last active {}", self.last) }
    }
}

/// When the last event arrived, and when the last one was lost.
pub(crate) struct Heard { pub at: String, lost: Option<String> }

impl fmt::Display for Heard {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str(&self.at)?;
        self.lost.iter().try_for_each(|at| write!(f, ", some events were lost, the last at {at}"))
    }
}

/// For each row in the status, the last event that arrived and the last one that did not. This reads the history
/// backwards. Most rows need one payload, since only a session with a gap can have losses. Its gap can also mean
/// that recording began in the middle. A damaged payload belongs to its row alone, a damaged journal to all.
fn latest<K: Eq + Hash>(store: &Store, key: impl Fn(Id, itl_standard::Client) -> Option<K>) -> HashMap<K, Result<Heard>> {
    let gaps: HashSet<_> = store.view().invocations().filter(|row| row.gap).map(|row| row.session).collect();
    let mut rows = HashMap::<K, Result<[Option<String>; 2]>>::new();
    let mut read = super::entries(store);
    for (_, id, session, sha256) in packs(store).rev() {
        let agent = store.view().session(session).expect("the session of a pack");
        let Some(key) = key(session, agent.client) else { continue };
        let row = rows.entry(key).or_insert_with(|| Ok([None, None]));
        let Ok([arrived, lost]) = row else { continue };
        if arrived.is_some() && (lost.is_some() || !gaps.contains(&session)) { continue; }
        let event = read(id, sha256).and_then(|entry|
            Ok((entry.event.kind == LOST, entry.event.occurred.ok_or("an event without a time")?)));
        match event {
            Ok((false, at)) => { arrived.get_or_insert(at); }
            Ok((true, at)) => { lost.get_or_insert(at); }
            Err(error) if arrived.is_none() => *row = Err(error),
            // An older one that cannot be read is lost as well.
            Err(_) => { lost.get_or_insert_with(|| "an unknown time".into()); }
        }
    }
    // If nothing arrived at all, the loss is what was last heard.
    rows.into_iter().map(|(key, row)| (key, row.map(|[arrived, lost]| {
        Heard { at: arrived.or_else(|| lost.clone()).unwrap_or_default(), lost }
    }))).collect()
}

/// When each of these sessions last reported something to this worktree.
pub(crate) fn reported(root: &Path, store: &Store, sessions: &HashSet<Id>) -> Result<HashMap<Id, Result<Heard>>> {
    let mut last = latest(store, |session, _| sessions.contains(&session).then_some(session));
    // Its queue can hold later ones. A pending event cannot repair a broken payload.
    for (_, queued) in ready(Queue::of(root)?.files()?) {
        if !sessions.contains(&queued.session) { continue; }
        let at = crate::sessions::timestamp(queued.at_ms);
        if let Ok(known) = last.entry(queued.session).or_insert_with(|| Ok(Heard { at: at.clone(), lost: None })) {
            if queued.event.kind == LOST { known.lost = Some(at); } else if known.at < at { known.at = at; }
        }
    }
    Ok(last)
}

/// The clients whose status is per worktree. Claude Code reports per running session.
pub(crate) fn heard(store: &Store) -> HashMap<&'static str, Result<Heard>> {
    latest(store, |_, kind| CLIENTS.iter().find(|client| client.kind == kind && client.name != "claude").map(|client| client.name))
}

/// Which of these conversations and tool starts were recorded by hooks here? A command
/// can introduce the session on its own. Check the selected calls in pack order so one
/// payload can answer many of them.
pub(crate) fn recorded(store: &Store, ids: &HashSet<Id>) -> (HashSet<Id>, HashSet<Id>) {
    let (mut sessions, mut starts) = (HashSet::new(), HashSet::new());
    let mut read = super::entries(store);
    for (_, id, session, pin) in packs(store) {
        if ids.contains(&session) { sessions.insert(session); }
        if !ids.contains(&id) { continue; }
        let Some(client) = store.view().session(session).and_then(|a| conversation(session, a)) else { continue };
        if read(id, pin).is_ok_and(|entry| entry.event.kind == "ToolStarted" && entry.event.source == client.source) {
            starts.insert(id);
        }
    }
    (sessions, starts)
}

/// What a conversation did at some second.
#[derive(Serialize)]
pub(crate) struct During {
    /// When its first event here happened.
    pub recorded_since: String,
    /// The turn of the first tool call that was running then, if there was one.
    pub turn: Option<Turn>,
}

#[derive(Serialize)]
pub(crate) struct Turn {
    pub began: String,
    /// How many it had started by then.
    pub tool_calls: usize,
}

/// None if hooks recorded nothing of this conversation here.
pub(crate) fn during(store: &Store, session: Id, second: u64) -> Result<Option<During>> {
    // Decode one pack at a time. A session may have gone on for months after this commit.
    let mut read = super::entries(store);
    let events = packs(store).filter(|(_, _, cause, _)| *cause == session)
        .map(|(_, id, _, pin)| read(id, pin).map(|entry| (id, entry.event)));
    at(events, second)
}

/// The journal and event offset have been verified against the receipt.
/// Count only this launch, agent and turn, up to the named start itself.
pub(crate) fn through(store: &Store, marker: &super::window::Boundary) -> Result<Option<During>> {
    let Some(turn) = marker.turn else { return Ok(None) };
    let mut read = super::entries(store);
    let (mut since, mut began, mut count) = (None, None, 0);
    for (offset, id, cause, pin) in packs(store) {
        if offset > marker.offset { break; }
        if cause != marker.session { continue; }
        let event = read(id, pin)?.event;
        let Some(time) = event.occurred.as_ref() else { continue };
        since.get_or_insert_with(|| time.clone());
        if event.version != 1 || event.inputs != [marker.launch]
            || !client(&event.source).is_some_and(|c| c.name == marker.client)
            || super::origin::handle(&event, "agent")? != marker.agent
            || super::origin::handle(&event, "turn")? != Some(turn) { continue; }
        match event.kind.as_str() {
            "PromptSubmitted" => began = Some(time.clone()),
            "ToolStarted" => count += 1,
            _ => continue,
        }
        if offset == marker.offset && id == marker.call {
            return Ok(since.map(|recorded_since| During {
                recorded_since, turn: began.map(|began| Turn { began, tool_calls: count }),
            }));
        }
    }
    Ok(None)
}

/// Historical message references have only Git's second. Compare each
/// journal's own turns without pairing a call or result across journals.
/// A stopped or interrupted turn followed by a later prompt is superseded.
/// Concurrent candidates remain unresolved.
pub(crate) fn across(stores: &[&Store], session: Id, second: u64) -> Result<(Option<usize>, Option<During>)> {
    if second > 253_402_300_799 { return Ok((None, None)); }
    let from = crate::sessions::timestamp(second * 1000);
    let to = crate::sessions::timestamp(second * 1000 + 999);
    let mut earliest: Option<String> = None;
    let mut candidates = Vec::new();
    for (index, store) in stores.iter().enumerate() {
        let mut read = super::entries(*store);
        let (mut last, mut closed) = (String::new(), false);
        let events = packs(store).filter(|(_, _, cause, _)| *cause == session).map(|(_, id, _, pin)| {
            let event = read(id, pin)?.event;
            if let Some(time) = event.occurred.as_ref().filter(|t| **t <= to && **t >= last) {
                if !event.data.contains_key("agent") && event.kind != "ToolFinished" {
                    last.clone_from(time);
                    closed = ENDS.contains(&event.kind.as_str());
                }
            }
            Ok((id, event))
        });
        if let Some(During { recorded_since, turn }) = at(events, second)? {
            if earliest.as_ref().is_none_or(|first| recorded_since < *first) { earliest = Some(recorded_since); }
            if let Some(turn) = turn { candidates.push((index, turn, last, closed)); }
        }
    }
    candidates.sort_by(|a, b| a.1.began.cmp(&b.1.began));
    let selected = candidates.pop().filter(|(_, latest, ..)| candidates.iter().all(|(_, _, last, closed)|
        last < &latest.began && (*closed || last < &from)));
    let (index, turn) = selected.map(|(i, turn, ..)| (i, turn)).unzip();
    Ok((index, earliest.map(|recorded_since| During { recorded_since, turn })))
}

fn at(events: impl Iterator<Item = Result<(Id, Event)>>, second: u64) -> Result<Option<During>> {
    // Git also takes dates after the year 9999. Their text does not sort like that of the times here.
    if second > 253_402_300_799 { return Ok(None); }
    let (from, to) = (crate::sessions::timestamp(second * 1000), crate::sessions::timestamp(second * 1000 + 999));
    let mut since = None::<String>;
    let (mut turns, mut running, mut at_work) = (Vec::<Turn>::new(), HashMap::new(), false);
    for row in events {
        let (id, event) = row?;
        let (kind, Some(at)) = (event.kind.as_str(), event.occurred) else { continue };
        if since.as_ref().is_none_or(|first| at < *first) { since = Some(at.clone()); }
        if at > to { continue; }
        let begins = matches!(kind, "PromptSubmitted" | "TurnStarted");
        if !event.data.contains_key("agent") && (begins || kind == "SessionStarted" || ENDS.contains(&kind)) {
            // A call can stay without a result. It ends with its turn at the latest, or when the session is resumed.
            if at < from { running.clear(); turns.clear(); }
            if begins { turns.push(Turn { began: at, tool_calls: 0 }); }
            at_work = begins;
        } else if let ("ToolStarted", true, Some(turn)) = (kind, at_work, turns.last_mut()) {
            turn.tool_calls += 1;
            running.insert(id, turns.len() - 1);
        } else if let ("ToolFinished", true, Some(start)) = (kind, at < from, event.inputs.get(1)) {
            running.remove(start);
        }
    }
    let turn = running.into_values().min().map(|first| turns.swap_remove(first));
    Ok(since.map(|recorded_since| During { recorded_since, turn }))
}

#[test]
fn a_commit_belongs_to_the_turn_whose_call_was_running() {
    // Each event with its time in milliseconds after second 100 and, for a call, its number.
    let time = |ms: i64| crate::sessions::timestamp((100_000 + ms) as u64);
    let event = |&(kind, ms, call): &(&str, i64, u128)| (Id(if kind == "ToolStarted" { call } else { 1000 }), Event {
        source: String::new(), key: String::new(), kind: kind.into(), version: 1, occurred: Some(time(ms)),
        inputs: vec![Id(1), Id(call)], data: Map::new(),
    });
    let turn = |events: &[_]| at(events.iter().map(event).map(Ok), 100).unwrap().unwrap().turn.map(|turn| (turn.began, turn.tool_calls));
    let (prompt, call) = (("PromptSubmitted", -9000, 0), ("ToolStarted", -500, 10));
    assert_eq!(turn(&[prompt, call]), Some((time(-9000), 1)));
    // Calls before and beside it count, later ones don't.
    let more = [prompt, ("ToolStarted", -8000, 9), ("ToolFinished", -7000, 9), call, ("ToolStarted", 999, 11), ("ToolStarted", 1000, 12)];
    assert_eq!(turn(&more), Some((time(-9000), 3)));
    // Git gives only the second. So a result or the next prompt in it can also have come after the commit.
    assert_eq!(turn(&[prompt, call, ("ToolFinished", 0, 10), ("TurnStopped", 1, 0), ("PromptSubmitted", 2, 0), ("ToolStarted", 3, 11)]), Some((time(-9000), 1)));
    assert_eq!(turn(&[prompt, call, ("ToolFinished", -1, 10)]), None);
    // Whatever ends the turn also ends a call without a result.
    for end in ["TurnStopped", "TurnFailed", "TurnInterrupted", "SessionEnded", "SessionStarted", "PromptSubmitted"] { assert_eq!(turn(&[prompt, call, (end, -1, 0)]), None, "{end}"); }
    assert_eq!(turn(&[prompt, ("TurnStopped", -8000, 0), call]), None);
    assert!(at(std::iter::empty(), 100).unwrap().is_none() && at(std::iter::once(Ok(event(&prompt))), u64::MAX).unwrap().is_none());
    assert!(at([Ok(event(&prompt)), Err("missing pack".into())].into_iter(), 100).is_err());
}

/// The events of a session name it as their cause. Those of a command name one launch.
fn packs(store: &Store) -> impl DoubleEndedIterator<Item = (u64, Id, Id, [u8; 32])> + '_ {
    store.attachments(APPLICATION).filter(|(_, _, cause, _)| store.view().session(*cause).is_some())
}

/// Every launch that hooks reported. Reads only their events, not the rest of the history's.
pub(crate) fn activity(store: &Store) -> Result<HashMap<Id, Activity>> {
    let mut launches = HashMap::<Id, Activity>::new();
    visit(store, packs(store), |row| {
        let (Some(launch), Some(client)) = (row.event.inputs.first(), client(&row.event.source)) else { return Ok(()) };
        let seen = launches.entry(*launch).or_default();
        seen.client = client.name;
        let asked = if client.reports("PromptSubmitted") { &mut seen.prompts } else { &mut seen.turns };
        let asked = asked.get_or_insert(0);
        if let Some(at) = row.event.occurred.as_ref().filter(|at| **at > seen.last) { seen.last.clone_from(at); }
        match row.event.kind.as_str() {
            "SessionEnded" => seen.ended = true,
            // With another prompt it went on after all.
            "PromptSubmitted" => (*asked, seen.ended) = (*asked + 1, false),
            "TurnStarted" if !row.event.data.contains_key("agent") => *asked += 1,
            "SubagentStarted" => seen.subagents += 1,
            "CompactionFinished" => seen.compactions += 1,
            LOST => seen.lost += 1,
            "ToolStarted" => (seen.tools, seen.unknown) = (seen.tools + 1, seen.unknown + 1),
            "ToolFinished" => {
                // Its start is the second input. A call without one still happened.
                if row.event.inputs.len() < 2 { (seen.tools, seen.unknown) = (seen.tools + 1, seen.unknown + 1); }
                let status = row.event.data.get("status").and_then(Value::as_str);
                if status == Some("failed") { seen.failed += 1; }
                if status.is_some_and(|status| status != "unknown") { seen.unknown = seen.unknown.saturating_sub(1); }
            }
            _ => {}
        }
        Ok(())
    })?;
    Ok(launches)
}
