//! Agent sessions as the client's own hooks report them. A hook puts one event into a queue and is done.
//! The queue goes into the history when a session starts, after each turn, and when it gets long.
//!
//! This keeps tool calls fast while the history is small enough to read again for each write. Before any
//! serious release that write has to get much cheaper, see "The queue for agents" in
//! engine/local/README.md.
pub(crate) mod claude;

use super::{identity, stage, visit, Event};
use crate::{observed, Result};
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
    let enabled = || {
        if client != "claude" || quiet { return None; }
        // The agent can move. Keep the checkout whose switch we actually checked.
        let start = env::var_os("CLAUDE_PROJECT_DIR").map(PathBuf::from).or_else(|| env::current_dir().ok())?;
        let (root, git) = checkout(&start).ok()?;
        Switch::of(&root, &git).ok()?.is_on().then_some(root)
    };
    let Some(root) = enabled() else {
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

/// Leave unreadable events for a later version or manual recovery.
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
    // Before taking the lock, stop at the first readable event. Opening a
    // writer replays the whole history, even if the queue has nothing to add.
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

/// A manual command can reuse a conversation's session ID. Only hook launches
/// have a session-scoped application event in their own start group.
fn launches(history: crate::report::History) -> HashMap<Id, Id> {
    let mut latest = HashMap::new();
    let mut starts = HashMap::new();
    for (group, _) in history.iter().flat_map(|h| h.groups()) {
        starts.clear();
        for row in group {
            match row.input.fact {
                Fact::Started { session, .. } => { starts.insert(session, row.input.id); }
                Fact::Extension { topic: APPLICATION, cause, .. } if !starts.is_empty() => {
                    if let Some(id) = starts.remove(&cause) { latest.insert(cause, id); }
                }
                _ => {}
            }
        }
    }
    latest
}

/// A result can arrive after the session resumes. Look up only the starts
/// it cites. Read a shared payload once even if several results cross batches.
fn owners(store: &Store, queued: &[Queued]) -> HashMap<Id, Id> {
    let mut requests = HashMap::new();
    for q in queued {
        let Some(call) = q.event.key.strip_suffix("/finish") else { continue };
        let id = identity(&q.event.source, &format!("{call}/start"));
        if let Some(Fact::Extension { topic: APPLICATION, cause, sha256 }) = store.view().record(id).map(|r| &r.fact) {
            if *cause == q.session { requests.entry(*sha256).or_insert_with(Vec::new).push((id, *cause)); }
        }
    }
    let mut owners = HashMap::new();
    for (pin, wanted) in requests {
        // Missing evidence leaves an unmatched finish. It must not hold up
        // subsequent unrelated sessions in the same queue.
        let Ok(pack) = super::unpack(store, pin) else { continue };
        for (id, session) in wanted {
            let Some(start) = pack.get(&id).map(|entry| &entry.event) else { continue };
            if start.kind != "ToolStarted" { continue; }
            if let Some(&launch) = start.inputs.first() {
                if store.view().invocation(launch).is_some_and(|row| row.session == session) {
                    owners.insert(id, launch);
                }
            }
        }
    }
    owners
}

/// The records for some queued events. They depend only on the history so far and on these events, so
/// events that were written before, but not yet taken off the queue, add nothing.
fn records(store: &Store, history: crate::report::History, queued: Vec<Queued>) -> Result<Vec<Record>> {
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

/// The sessions a worktree knows from hooks, with those that still wait in its queue.
pub(crate) fn reported(root: &Path) -> Result<HashSet<Id>> {
    let store = Store::read(root)?;
    let mut known: HashSet<_> = packs(&store).map(|(_, _, session, _)| session).collect();
    known.extend(Queue::of(root)?.files()?.iter().filter_map(|file| waiting(file).map(|q| q.session)));
    Ok(known)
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
