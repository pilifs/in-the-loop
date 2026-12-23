//! Agent sessions as the client's own hooks report them. A hook puts one event into a queue and is done.
//! The queue goes into the history when a session starts, after each turn, and when it gets long.
//!
//! This keeps tool calls fast while the history is small enough to read again for each write. Before any
//! serious release that write has to get much cheaper, see "The queue for agents" in
//! engine/local/README.md.
mod agy;
mod caller;
mod claude;
mod codex;
pub(crate) use caller::{asker, caller, Asker, Caller};

use super::{identity, stage, unpack, visit, Event};
use crate::{observed, report::History, Result};
use itl_adapters::{git, Commit};
use itl_engine::{journal, sha256};
use itl_local::{agents::{checkout, Queue, Switch}, fresh, Store, APPLICATION};
use itl_standard::{Agent, Archive, Fact, Id, Invocation, Record, Source, View};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::{value::RawValue, Map, Value};
use std::{
    collections::{HashMap, HashSet}, env, ffi::OsStr, fs, hash::Hash, io::{self, Read}, path::{Path, PathBuf},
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

/// A private handle for something the client named. The same name gives the same handle in every
/// checkout, and nobody can read the name from it.
fn handle(parts: &[&str]) -> Id {
    let hash = sha256([&["itl-hook/v1"], parts].concat().join("\0").as_bytes());
    Id(u128::from_be_bytes(hash[..16].try_into().unwrap()))
}

/// The session that stands for one conversation, however often it is resumed.
pub(crate) fn session(client: &str, conversation: &str) -> Id { handle(&["session", client, conversation]) }

/// A private handle for something that the client named within this conversation.
fn within(session: Id, what: &str, id: &str) -> String { handle(&[what, &session.to_string(), id]).to_string() }

/// The fields of one call. Each is read on its own, so that a field of an unexpected type costs only itself.
struct Call<'a>(HashMap<String, &'a RawValue>);

impl<'a> Call<'a> {
    fn of(json: &'a [u8]) -> Option<Self> { serde_json::from_slice(json).ok().map(Self) }

    fn get<T: DeserializeOwned>(&self, name: &str) -> Option<T> { serde_json::from_str(self.0.get(name)?.get()).ok() }

    fn text(&self, name: &str) -> Option<String> { self.get(name).filter(|text: &String| !text.is_empty()) }

    /// One of the known words, never the client's own text.
    fn word(&self, name: &str, known: &[&'static str]) -> &'static str {
        let text = self.text(name);
        known.iter().find(|word| Some(**word) == text.as_deref()).copied().unwrap_or("unknown")
    }

    /// The fields of an object inside. It can be large, or not an object at all.
    fn inside(&self, name: &str) -> Self {
        Self(self.0.get(name).and_then(|raw| serde_json::from_str(raw.get()).ok()).unwrap_or_default())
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
    fn new(client: &Client, conversation: &str, kind: &'static str) -> Self {
        Self { session: session(client.name, conversation), kind, key: None, data: Map::new() }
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

/// The project that a call belongs to and what it reports, if recording is on there.
fn accept(client: &Client, input: impl Read) -> Option<(PathBuf, Report)> {
    let on = |start: PathBuf| {
        let (root, git) = checkout(start.is_absolute().then_some(&start)?).ok()?;
        Switch::of(&root, &git).ok()?.is_on().then_some(root)
    };
    let known = match client.start { Start::Process(start) => Some(on(start()?)?), Start::Message(_) => None };
    let mut json = Vec::new();
    if input.take(LIMIT + 1).read_to_end(&mut json).ok()? as u64 > LIMIT { return None; }
    let call = Call::of(&json)?;
    let root = match client.start { Start::Message(start) => on(start(&call)?)?, Start::Process(_) => known? };
    Some((root, (client.read)(&call)?))
}

/// The user can leave one session out. A run with a recorder of its own is recorded once, not twice.
pub(crate) fn left_out() -> bool {
    env::var_os("ITL_HOOKS").is_some_and(|value| value == "off")
        || ["ITL_EVENT_NATIVE", "ITL_EVENT_INPUT"].iter().any(|name| env::var_os(name).is_some())
}

fn observe(name: &str, input: impl Read) -> Result<()> {
    let Some(client) = CLIENTS.iter().find(|client| client.name == name && !left_out()) else { return Ok(()) };
    let Some((root, report)) = accept(client, input) else { return Ok(()) };
    let at_ms = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis().try_into()?;
    let starts = report.kind == "SessionStarted";
    // Others still wait for a subagent that stops.
    let pause = starts || !report.data.contains_key("agent")
        && matches!(report.kind, "TurnStopped" | "TurnFailed" | "TurnInterrupted" | "SessionEnded");
    let head = if starts { git::resolve(&root, "HEAD").ok() } else { None };
    let queue = Queue::of(&root)?;
    let before = queue.count_up_to(MOST)?;
    if before < MOST { queue.add(&serde_json::to_vec(&Queued::new(client, report, at_ms, head)?)?)?; }
    // While writing fails, not every call may try it again. The agent waits for each try.
    if pause || (before + 1) % FULL == 0 { write(&root)?; }
    Ok(())
}

/// A waiting event, if this version can read it. The others stay where they are.
fn waiting(file: &Path) -> Option<Queued> {
    let queued: Queued = serde_json::from_slice(&crate::capture::read_file(file).ok()?).ok()?;
    (matches!(queued.format, 1 | FORMAT) && client(&queued.event.source).is_some()).then_some(queued)
}

/// Let a view of this checkout include what still waits. If that cannot be written now, the view shows
/// the history as it is.
pub(crate) fn catch_up(root: &Path) { let _ = write(root); }

/// Move the queue into the history.
pub(crate) fn write(root: &Path) -> Result<()> {
    let queue = Queue::of(root)?;
    // One readable event is enough to open the history, which is the expensive part.
    while queue.files()?.iter().any(|file| waiting(file).is_some()) {
        let (store, history) = Store::writer_with_history(root)?;
        // Look again. Another process may have written them while this one waited for its turn.
        let (files, queued): (Vec<_>, Vec<_>) = queue.files()?.into_iter()
            .filter_map(|file| waiting(&file).map(|event| (file, event))).take(4 * FULL).unzip();
        let rows = records(&store, history, queued)?;
        if !rows.is_empty() { store.append(rows)?; }
        for file in files {
            match fs::remove_file(file) {
                Err(e) if e.kind() != io::ErrorKind::NotFound => return Err(e.into()),
                _ => {}
            }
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
        Err(error) => Some(format!("Events still wait to be written: {} in {dir} ({error})", files.len())),
        // Others can arrive at any moment and are fine.
        Ok(()) => {
            let unread = files.iter().filter(|file| waiting(file).is_none() && file.exists()).count();
            (unread > 0).then(|| format!("Events damaged or from a newer itl: {unread} in {dir}"))
        }
    })
}

/// Only hook launches arrive in the same group as events of their session.
/// A single queue flush can contain several launches of the same session.
fn launches(history: &journal::History<Archive>, through: u64) -> impl Iterator<Item = (Id, Id)> + '_ {
    history.groups().take_while(move |(_, group)| group.head().next <= through).flat_map(|(group, _)| {
        let mut sessions = HashSet::new();
        let mut starts = Vec::new();
        for row in group {
            match row.input.fact {
                Fact::Started { session, .. } => starts.push((session, row.input.id)),
                Fact::Extension { topic: APPLICATION, cause, .. } if !starts.is_empty() => { sessions.insert(cause); }
                _ => {}
            }
        }
        starts.into_iter().filter(move |(session, _)| sessions.contains(session))
    })
}

/// A tool result can arrive after its conversation was resumed. It belongs to the launch that started
/// the call. Returns that launch for each earlier start that one of these results names.
fn owners(store: &Store, queued: &[Queued]) -> HashMap<Id, Id> {
    // The results of one batch can reach hundreds of packs. Go through them one at a time.
    let mut packs = HashMap::<_, Vec<_>>::new();
    for Queued { session, event, .. } in queued {
        let Some(call) = event.key.strip_suffix("/finish") else { continue };
        let start = identity(&event.source, &format!("{call}/start"));
        if let Some(Fact::Extension { cause, sha256, .. }) = store.view().record(start).map(|row| &row.fact) {
            if cause == session { packs.entry(*sha256).or_default().push(start); }
        }
    }
    let mut owners = HashMap::new();
    for (sha256, starts) in packs {
        // If a pack is missing, its results stay without a start. They must not hold up the rest.
        let Ok(pack) = unpack(store, sha256) else { continue };
        owners.extend(starts.into_iter().filter_map(|start| Some((start, *pack.get(&start)?.event.inputs.first()?))));
    }
    owners
}

/// The records for some queued events. They depend only on the history so far and on these events, so
/// events that were written before, but not yet taken off the queue, add nothing.
fn records(store: &Store, history: History, queued: Vec<Queued>) -> Result<Vec<Record>> {
    let view = store.view();
    let mut rows = Vec::new();
    let mut seen = HashSet::new();
    let mut launches: HashMap<_, _> = history.iter().flat_map(|h| launches(h, h.head().next)).collect();
    let mut owners = owners(store, &queued);
    let mut sessions: Vec<(Id, Vec<Event>)> = Vec::new();
    for Queued { session, at_ms, head, mut event, .. } in queued {
        let id = event.id()?;
        if view.record(id).is_some() || !seen.insert(id) { continue; }
        let starts = event.kind == "SessionStarted";
        let latest = launches.get(&session).copied();
        // Someone closed a session that was never recorded. Its end alone is not worth a session.
        if latest.is_none() && event.kind == "SessionEnded" { continue; }
        // Each start of the client is a launch of its own within the same session.
        let launch = match latest.filter(|_| !starts) {
            Some(launch) => launch,
            None => {
                if latest.is_none() && view.session(session).is_none() {
                    let agent = client(&event.source).ok_or("unknown client")?.agent(session);
                    rows.push(Record::new(session, Source::Harness, Fact::Session { agent }));
                }
                let base = head.split_first().and_then(|(id, parents)|
                    observed(store, &mut rows, Commit { id: id.clone(), parents: parents.to_vec() }, Source::Git).ok());
                let launch = handle(&["launch", &session.to_string(), &event.key]);
                rows.push(Record::new(launch, Source::Harness, Fact::Started { session, at_ms, base, instructions: None }));
                // Recording was switched on during the session, or its start never arrived.
                if !starts { rows.push(Record::new(fresh()?, Source::Harness, Fact::Gap { invocation: launch })); }
                launch
            }
        };
        launches.insert(session, launch);
        event.inputs = vec![launch];
        if event.kind == "ToolStarted" {
            owners.insert(id, launch);
        } else if let Some(call) = event.key.strip_suffix("/finish") {
            let start = identity(&event.source, &format!("{call}/start"));
            if let Some(&owner) = owners.get(&start) { event.inputs = vec![owner, start]; }
        }
        match sessions.iter_mut().find(|(known, _)| *known == session) {
            Some((_, events)) => events.push(event),
            None => sessions.push((session, vec![event])),
        }
    }
    for (session, events) in sessions { stage(store, session, None, events, &mut rows)?; }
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
            subagents: all.subagents + one.subagents, compactions: all.compactions + one.compactions, ..one
        })
    }
}

impl std::fmt::Display for Activity {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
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

/// Read just the last payload for each row in the status. A damaged payload
/// belongs to that row alone. A damaged journal still fails the whole worktree.
fn latest<K: Eq + Hash>(store: &Store, key: impl Fn(Id, itl_standard::Client) -> Option<K>) -> HashMap<K, Result<String>> {
    let mut last = HashMap::new();
    for (_, id, session, sha256) in packs(store) {
        let agent = store.view().session(session).expect("the session of a pack");
        if let Some(key) = key(session, agent.client) { last.insert(key, (id, sha256)); }
    }
    last.into_iter().map(|(key, (id, sha256))| {
        let time = unpack(store, sha256).and_then(|mut pack|
            pack.remove(&id).and_then(|entry| entry.event.occurred).ok_or_else(|| "an event without a time".into()));
        (key, time)
    }).collect()
}

/// When each of these sessions last reported something to this worktree.
pub(crate) fn reported(root: &Path, store: &Store, sessions: &HashSet<Id>) -> Result<HashMap<Id, Result<String>>> {
    let mut last = latest(store, |session, _| sessions.contains(&session).then_some(session));
    // Its queue can hold later ones. A pending event cannot repair a broken payload.
    for queued in Queue::of(root)?.files()?.iter().filter_map(|file| waiting(file)) {
        if !sessions.contains(&queued.session) { continue; }
        let at = crate::sessions::timestamp(queued.at_ms);
        if last.get(&queued.session).is_none_or(|known| known.as_ref().is_ok_and(|time| *time < at)) {
            last.insert(queued.session, Ok(at));
        }
    }
    Ok(last)
}

/// The clients whose status is per worktree. Claude Code reports per running session.
pub(crate) fn heard(store: &Store) -> HashMap<&'static str, Result<String>> {
    latest(store, |_, kind| CLIENTS.iter().find(|client| client.kind == kind && client.name != "claude").map(|client| client.name))
}

/// The events of a session name it as their cause. Those of a command name one launch.
fn packs(store: &Store) -> impl Iterator<Item = (u64, Id, Id, [u8; 32])> + '_ {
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
