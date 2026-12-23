//! Agent sessions as the client's own hooks report them. A hook puts one event into a queue and is done.
//! The queue goes into the history when a session starts, after each turn, and when it gets long.
//!
//! This keeps tool calls fast while the history is small enough to read again for each write. Before any
//! serious release that write has to get much cheaper, see "The queue for agents" in
//! engine/local/README.md.
pub(crate) mod claude;

use super::{identity, stage, unpack, visit, Event};
use crate::{observed, report::History, Result};
use itl_adapters::{git, Commit};
use itl_engine::sha256;
use itl_local::{agents::{checkout, Queue, Switch}, fresh, Store, APPLICATION};
use itl_standard::{Agent, Client, Fact, Id, Record, Source};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use std::{
    collections::{HashMap, HashSet}, env, fs, io::{self, Read}, path::{Path, PathBuf}, time::{SystemTime, UNIX_EPOCH},
};

pub(super) const CLAUDE: &str = "hook/claude";
const FORMAT: u32 = 1;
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

/// One hook call, reduced to what itl keeps.
pub(crate) struct Report {
    session: Id,
    kind: &'static str,
    /// Names the occurrence if the client did. A call without one gets a fresh name.
    key: Option<String>,
    data: Map<String, Value>,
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
    fn new(report: Report, at_ms: u64, head: Option<Commit>) -> Result<Self> {
        let Report { session, kind, key, mut data } = report;
        // Which itl took the call. A session can outlast several updates.
        let (commit, rest) = env!("ITL_SOURCE").split_once(',').unwrap_or((env!("ITL_SOURCE"), ""));
        data.insert("build".into(), format!("{commit}{}", if rest.contains("changes") { "+" } else { "" }).into());
        let event = Event {
            source: CLAUDE.into(), key: key.map_or_else(|| Ok(fresh()?.to_string()), Ok::<_, Box<dyn std::error::Error>>)?,
            kind: kind.into(), version: 1, occurred: Some(crate::sessions::timestamp(at_ms)), inputs: vec![], data,
        };
        let head = head.map_or(vec![], |head| [vec![head.id], head.parents].concat());
        Ok(Self { format: FORMAT, session, at_ms, head, event })
    }
}

/// Take one call from a client. It must never stop, delay or change the agent's work, so it says
/// nothing and always succeeds. `itl agents` shows what has arrived.
pub(crate) fn receive(client: &str) { let _ = observe(client); }

fn observe(client: &str) -> Result<()> {
    let mut input = io::stdin().lock();
    // The user can leave one session out. A run with a recorder of its own is recorded once, not twice.
    let quiet = env::var_os("ITL_HOOKS").is_some_and(|value| value == "off")
        || ["ITL_EVENT_NATIVE", "ITL_EVENT_INPUT"].iter().any(|name| env::var_os(name).is_some());
    // The folder the session started in. The agent can move, but the conversation stays with its project.
    let start = env::var_os("CLAUDE_PROJECT_DIR").map(PathBuf::from).or_else(|| env::current_dir().ok());
    let project = start.filter(|_| client == "claude" && !quiet).and_then(|start| checkout(&start).ok())
        .filter(|(root, git)| Switch::of(root, git).is_ok_and(|switch| switch.is_on()));
    let Some((root, _)) = project else {
        // Let the client finish its write. Nothing of it is looked at or kept.
        io::copy(&mut input, &mut io::sink())?;
        return Ok(());
    };
    let mut json = Vec::new();
    input.by_ref().take(LIMIT + 1).read_to_end(&mut json)?;
    if json.len() as u64 > LIMIT {
        io::copy(&mut input, &mut io::sink())?;
        return Ok(());
    }
    let Some(report) = claude::read(&json) else { return Ok(()) };
    drop(json);
    let at_ms = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis().try_into()?;
    let starts = report.kind == "SessionStarted";
    let pause = starts || matches!(report.kind, "TurnStopped" | "TurnFailed" | "TurnInterrupted" | "SessionEnded");
    let head = if starts { git::resolve(&root, "HEAD").ok() } else { None };
    let queue = Queue::of(&root)?;
    let before = queue.count_up_to(MOST)?;
    if before < MOST { queue.add(&serde_json::to_vec(&Queued::new(report, at_ms, head)?)?)?; }
    // While writing fails, not every call may try it again. The agent waits for each try.
    if pause || (before + 1) % FULL == 0 { write(&root)?; }
    Ok(())
}

/// A waiting event, if this version can read it. The others stay where they are.
fn waiting(file: &Path) -> Option<Queued> {
    let queued: Queued = serde_json::from_slice(&crate::capture::read_file(file).ok()?).ok()?;
    (queued.format == FORMAT).then_some(queued)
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
        // Each start of the client is a launch of its own within the same session.
        let launch = match latest.filter(|_| !starts) {
            Some(launch) => launch,
            None => {
                if latest.is_none() && view.session(session).is_none() {
                    let agent = Agent { id: handle(&["agent", &session.to_string()]), client: Client::Claude };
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
    prompts: usize,
    tools: usize,
    failed: usize,
    subagents: usize,
    compactions: usize,
    ended: bool,
    /// The time of its last event.
    last: String,
}

impl Activity {
    /// A whole conversation, from its launches in their order.
    pub fn total<'a>(launches: impl Iterator<Item = &'a Self>) -> Option<Self> {
        launches.cloned().reduce(|all, one| Self {
            prompts: all.prompts + one.prompts, tools: all.tools + one.tools, failed: all.failed + one.failed,
            subagents: all.subagents + one.subagents, compactions: all.compactions + one.compactions, ..one
        })
    }
}

impl std::fmt::Display for Activity {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        let count = |n: usize, one: &str| format!("{n} {one}{}", if n == 1 { "" } else { "s" });
        write!(f, "{}, {}", count(self.prompts, "prompt"), count(self.tools, "tool call"))?;
        if self.failed > 0 { write!(f, " ({} failed)", self.failed)?; }
        if self.subagents > 0 { write!(f, ", {}", count(self.subagents, "subagent"))?; }
        if self.compactions > 0 { write!(f, ", {}", count(self.compactions, "compaction"))?; }
        if self.ended { f.write_str(", ended") } else { write!(f, ", last active {}", self.last) }
    }
}

/// The last event reported for each running conversation. Only open the
/// last pack of each selected session. A missing pack leaves that session
/// in the map with no time, distinct from a session with no reports.
pub(crate) fn reported(root: &Path, sessions: impl Iterator<Item = Id>) -> Result<HashMap<Id, Option<String>>> {
    let store = Store::read(root)?;
    let selected: HashSet<_> = sessions.collect();
    let latest: HashMap<_, _> = packs(&store).filter(|(_, _, session, _)| selected.contains(session))
        .map(|(_, id, session, pin)| (session, (id, pin))).collect();
    let mut times = HashMap::new();
    for (session, (id, pin)) in latest {
        let at = unpack(&store, pin).ok().and_then(|mut pack| pack.remove(&id)).and_then(|entry| entry.event.occurred);
        times.insert(session, at);
    }
    for queued in Queue::of(root)?.files()?.iter().filter_map(|file| waiting(file)) {
        if selected.contains(&queued.session) {
            let at = crate::sessions::timestamp(queued.at_ms);
            let last = times.entry(queued.session).or_default();
            if last.as_ref().is_none_or(|previous| at > *previous) { *last = Some(at); }
        }
    }
    Ok(times)
}

/// The events of a session name it as their cause. Those of a command name one launch.
fn packs(store: &Store) -> impl Iterator<Item = (u64, Id, Id, [u8; 32])> + '_ {
    store.attachments(APPLICATION).filter(|(_, _, cause, _)| store.view().session(*cause).is_some())
}

/// Every launch that hooks reported. Reads only their events, not the rest of the history's.
pub(crate) fn activity(store: &Store) -> Result<HashMap<Id, Activity>> {
    let mut launches = HashMap::<Id, Activity>::new();
    visit(store, packs(store), |row| {
        let Some(launch) = row.event.inputs.first() else { return Ok(()) };
        let seen = launches.entry(*launch).or_default();
        if let Some(at) = row.event.occurred.as_ref().filter(|at| **at > seen.last) { seen.last.clone_from(at); }
        match row.event.kind.as_str() {
            "SessionEnded" => seen.ended = true,
            // With another prompt it went on after all.
            "PromptSubmitted" => (seen.prompts, seen.ended) = (seen.prompts + 1, false),
            "SubagentStarted" => seen.subagents += 1,
            "CompactionFinished" => seen.compactions += 1,
            "ToolStarted" => seen.tools += 1,
            "ToolFinished" => {
                // Its start is the second input. A call without one still happened.
                if row.event.inputs.len() < 2 { seen.tools += 1; }
                if row.event.data.get("status").is_some_and(|status| status == "failed") { seen.failed += 1; }
            }
            _ => {}
        }
        Ok(())
    })?;
    Ok(launches)
}
