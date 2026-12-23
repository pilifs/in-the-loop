//! Agent sessions as the client's own hooks report them. A hook puts one event into a queue and is done.
//! The queue goes into the history when a session starts, after each turn, and when it gets long.
//!
//! This keeps tool calls fast while the history is small enough to read again for each write. Before any
//! serious release that write has to get much cheaper, see "The queue for agents" in
//! engine/local/README.md.
mod agy;
mod claude;
mod codex;

use super::{identity, stage, unpack, visit, Event};
use crate::{observed, report::History, Result};
use itl_adapters::{git, Commit};
use itl_engine::sha256;
use itl_local::{agents::{checkout, Queue, Switch}, fresh, Store, APPLICATION};
use itl_standard::{Agent, Fact, Id, Record, Source};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::{value::RawValue, Map, Value};
use std::{
    collections::{HashMap, HashSet}, env, fs, io::{self, Read}, path::{Path, PathBuf}, time::{SystemTime, UNIX_EPOCH},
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
    /// The folder that a conversation belongs to.
    start: Start,
    read: fn(&Call) -> Option<Report>,
}

enum Start {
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
}

// Format 1 readers assume Claude for every queued session, regardless of
// the source. Keep those readers from consuming another client's starts.
const ORIGINAL: u32 = 1;
const MULTI_CLIENT: u32 = 2;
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

    /// A private handle for something that the client named within this conversation.
    fn within(&self, what: &str, id: &str) -> String { handle(&[what, &self.session.to_string(), id]).to_string() }

    /// One end of a tool call. Both ends carry its ID, and two deliveries of one end count once.
    fn tool(mut self, client: &Client, id: Option<String>, category: &str, status: &str) -> Self {
        self.set("tool", category);
        let end = if self.kind == "ToolStarted" { "start" } else { "finish" };
        if end == "finish" { self.set("status", status); }
        self.key = id.map(|id| {
            // Codex and agy children have separate calls in a shared session.
            // Keep Claude's existing handles, including across an upgrade.
            let call = match self.data.get("agent").and_then(Value::as_str) {
                Some(agent) if client.name != "claude" => handle(&["call", &self.session.to_string(), agent, &id]).to_string(),
                _ => self.within("call", &id),
            };
            format!("{call}/{end}")
        });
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
        let format = if client.name == "claude" { ORIGINAL } else { MULTI_CLIENT };
        Ok(Self { format, session, at_ms, head, event })
    }
}

/// Take one call from a client. It must never stop, delay or change the agent's work, so it says
/// nothing and always succeeds. `itl agents` shows what has arrived.
pub(crate) fn receive(name: &str) {
    let mut input = io::stdin().lock();
    let _ = observe(name, &mut input);
    // A disabled or rejected call must still let the client finish writing.
    let _ = io::copy(&mut input, &mut io::sink());
}

fn enabled(start: PathBuf) -> Option<PathBuf> {
    if !start.is_absolute() { return None; }
    let (root, git) = checkout(&start).ok()?;
    Switch::of(&root, &git).ok()?.is_on().then_some(root)
}

/// Check the switch before buffering tool output where the process
/// identifies the project. Otherwise use the same decoded call for both.
fn delivery(client: &Client, input: impl Read) -> Option<(PathBuf, Report)> {
    let load = || {
        let mut bytes = Vec::new();
        input.take(LIMIT + 1).read_to_end(&mut bytes).ok()?;
        (bytes.len() as u64 <= LIMIT).then_some(bytes)
    };
    let bytes;
    let (root, call) = match client.start {
        Start::Process(folder) => {
            let root = enabled(folder()?)?;
            bytes = load()?;
            (root, Call::of(&bytes)?)
        }
        Start::Message(folder) => {
            bytes = load()?;
            let call = Call::of(&bytes)?;
            (enabled(folder(&call)?)?, call)
        }
    };
    Some((root, (client.read)(&call)?))
}

fn observe(name: &str, input: impl Read) -> Result<()> {
    // The user can leave one session out. A run with a recorder of its own is recorded once, not twice.
    let quiet = env::var_os("ITL_HOOKS").is_some_and(|value| value == "off")
        || ["ITL_EVENT_NATIVE", "ITL_EVENT_INPUT"].iter().any(|name| env::var_os(name).is_some());
    let Some(client) = CLIENTS.iter().find(|client| client.name == name && !quiet) else { return Ok(()) };
    let Some((root, report)) = delivery(client, input) else { return Ok(()) };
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
    (matches!(queued.format, ORIGINAL | MULTI_CLIENT) && client(&queued.event.source).is_some()).then_some(queued)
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

/// The latest launch of each conversation. itl run can add commands to the same session, but only the
/// launch that a hook opened came into the history together with events of its session.
fn launches(history: History) -> HashMap<Id, Id> {
    let mut latest = HashMap::new();
    for (group, _) in history.iter().flat_map(|history| history.groups()) {
        let mut starts = HashMap::new();
        for row in group {
            match row.input.fact {
                Fact::Started { session, .. } => { starts.insert(session, row.input.id); }
                Fact::Extension { topic: APPLICATION, cause, .. } => latest.extend(starts.remove(&cause).map(|id| (cause, id))),
                _ => {}
            }
        }
    }
    latest
}

/// A tool result can arrive after its conversation was resumed. It belongs to the launch that started
/// the call. Returns that launch for each earlier start that one of these results names.
fn owners(store: &Store, queued: &[Queued]) -> HashMap<Id, Id> {
    // Group the requested IDs, not the decoded contents of every earlier
    // pack. A batch of late results can reach hundreds of different packs.
    let mut requests = HashMap::new();
    for Queued { session, event, .. } in queued {
        let Some(call) = event.key.strip_suffix("/finish") else { continue };
        let start = identity(&event.source, &format!("{call}/start"));
        if let Some(Fact::Extension { topic: APPLICATION, cause, sha256 }) = store.view().record(start).map(|r| &r.fact) {
            if cause == session { requests.entry(*sha256).or_insert_with(Vec::new).push((start, *session)); }
        }
    }
    let mut owners = HashMap::new();
    for (pin, starts) in requests {
        // A missing pack leaves only its own results unmatched.
        let Ok(pack) = unpack(store, pin) else { continue };
        for (start, session) in starts {
            let Some(entry) = pack.get(&start).filter(|e| e.event.kind == "ToolStarted") else { continue };
            let Some(&launch) = entry.event.inputs.first() else { continue };
            if store.view().invocation(launch).is_some_and(|row| row.session == session) {
                owners.insert(start, launch);
            }
        }
    }
    owners
}

/// The records for some queued events. They depend only on the history so far and on these events, so
/// events that were written before, but not yet taken off the queue, add nothing.
fn records(store: &Store, history: History, queued: Vec<Queued>) -> Result<Vec<Record>> {
    let view = store.view();
    let mut rows = Vec::new();
    let mut seen = HashSet::new();
    let mut launches = launches(history);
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
                    let client = client(&event.source).ok_or("unknown client")?.kind;
                    let agent = Agent { id: handle(&["agent", &session.to_string()]), client };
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
    for (session, events) in sessions { stage(store, session, events, &mut rows)?; }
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

/// Select the last event in journal order for each requested row before
/// opening any payload. A missing pack leaves only its row without a time.
fn latest<K: Eq + std::hash::Hash>(store: &Store, key: impl Fn(Id, itl_standard::Client) -> Option<K>)
    -> HashMap<K, Option<String>>
{
    let mut last = HashMap::new();
    for (_, id, session, pin) in store.attachments(APPLICATION) {
        let Some(agent) = store.view().session(session) else { continue };
        if let Some(key) = key(session, agent.client) { last.insert(key, (id, pin, agent.client)); }
    }
    last.into_iter().map(|(key, (id, pin, kind))| {
        let at = unpack(store, pin).ok().and_then(|mut pack| pack.remove(&id))
            .filter(|entry| client(&entry.event.source).is_some_and(|c| c.kind == kind))
            .and_then(|entry| entry.event.occurred);
        (key, at)
    }).collect()
}

/// A running conversation may still have events waiting in its worktree.
pub(crate) fn reported(root: &Path, sessions: impl Iterator<Item = Id>) -> Result<HashMap<Id, Option<String>>> {
    let selected: HashSet<_> = sessions.collect();
    let mut times = latest(&Store::read(root)?, |session, _| selected.contains(&session).then_some(session));
    for queued in Queue::of(root)?.files()?.iter().filter_map(|file| waiting(file)) {
        if selected.contains(&queued.session) {
            let at = crate::sessions::timestamp(queued.at_ms);
            let last = times.entry(queued.session).or_default();
            if last.as_ref().is_none_or(|previous| at > *previous) { *last = Some(at); }
        }
    }
    Ok(times)
}

/// Clients without a session list each get one row in this worktree.
pub(crate) fn heard(root: &Path) -> Result<HashMap<&'static str, Option<String>>> {
    Ok(latest(&Store::read(root)?, |_, kind| {
        CLIENTS.iter().find(|c| c.kind == kind && c.name != "claude").map(|c| c.name)
    }))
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
