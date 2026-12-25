//! Qualify a native tool start or a managed attempt at the time of a commit.
//! Never include a client ID, path or payload text.
mod managed;

use super::{entries, hooks, Event};
use crate::Result;
use itl_local::{agents::checkout, Known, Lookup, APPLICATION};
use itl_standard::{Id, Invocation};
use serde_json::{json, Value};
use std::{env, fs, io::{self, Write}, path::{Path, PathBuf}};

pub(crate) struct Start {
    pub launch: Id,
    pub offset: u64,
    pub head: String,
    pub turn: Option<Id>,
    pub agent: Option<Id>,
    pub incomplete: bool,
}

/// Check the owner in the start itself. A resumed session can already have a
/// different latest launch, even while a command from the first is running.
fn owned(event: &Event, source: &str, session: Id, launch: &Invocation) -> bool {
    event.version == 1 && event.source == source && event.kind == "ToolStarted"
        && event.inputs == [launch.id] && launch.session == session
}

pub(super) fn handle(event: &Event, key: &str) -> Result<Option<Id>> {
    Ok(event.data.get(key).map(|value| value.as_str().ok_or("invalid handle")?.parse::<Id>()).transpose()?)
}

pub(crate) fn start(store: &Lookup, client: &str, session: Id, call: Id) -> Result<Option<Start>> {
    let Some(owner) = store.session(session)?.and_then(|agent| hooks::conversation(session, agent)) else {
        return Ok(None);
    };
    if owner.name != client { return Ok(None); }
    // An application may use the same source and key. Only a hook files the
    // attachment under the session itself, rather than under an application.
    let Some(row) = store.attachment(call)? else { return Ok(None) };
    if row.topic != APPLICATION || row.cause != session { return Ok(None); }
    let event = entries(store)(call, row.sha256)?.event;
    let [id] = event.inputs.as_slice() else { return Ok(None) };
    let Some(launch) = store.invocation(*id)? else { return Ok(None) };
    if !owned(&event, owner.source, session, &launch) { return Ok(None); }
    let Some((offset, head)) = store.position(call)? else { return Ok(None) };
    Ok(Some(Start {
        launch: launch.id, offset, head: head.sha256, turn: handle(&event, "turn")?, agent: handle(&event, "agent")?, incomplete: launch.gap,
    }))
}

fn unavailable(gap: &str) -> Value { json!({"version": 1, "basis": "unavailable", "gap": gap}) }

struct Evidence {
    journal: String,
    head: String,
    start: Option<Start>,
}

fn recorded(root: &Path, client: &str, caller: hooks::Caller) -> Result<Option<Evidence>> {
    let session = caller.session;
    // If a write failed, still check for an earlier durable start.
    let _ = hooks::through_start(root, client, session, caller.call);
    let Some(store) = Lookup::reader(root)? else { return Ok(None) };
    // A command can introduce its session by itself, without any hook.
    if store.session(session)? != Some(caller.agent) || store.launch(session)?.is_none() { return Ok(None); }
    let journal = store.path().file_name().and_then(|name| name.to_str()).ok_or("missing journal")?.to_owned();
    let head = store.head().ok_or("empty journal")?.sha256.clone();
    let start = caller.call.map(|call| start(&store, client, session, call)).transpose()?.flatten();
    Ok(Some(Evidence { journal, head, start }))
}

pub(super) fn capture() -> Result<Value> {
    if env::var_os("ITL_WRITER_SERVICE").is_some() || env::var_os("ITL_EVENT_NATIVE").is_some() {
        return Ok(unavailable("unavailable"));
    }
    // A managed leg switches off native hooks. Never fall back to an
    // enclosing session if its own launch cannot be confirmed.
    if ["ITL_EVENT_INVOCATION", "ITL_EVENT_START", "ITL_EVENT_SESSION", "ITL_EVENT_INPUT"]
        .iter().any(|name| env::var_os(name).is_some()) {
        return Ok(super::worker::capture().or_else(|_| managed::capture()).unwrap_or_else(|_| unavailable("managed")));
    }
    let (destination, common) = checkout(&env::current_dir()?)?;
    let (caller, pid) = hooks::caller_process(&destination)?;
    let session = caller.session;
    let client = hooks::conversation(session, caller.agent).ok_or("unknown caller")?;
    // Claude names the project of its hooks. Otherwise Claude and Codex
    // run hooks in the client's directory, even when the command changes it.
    let project = if client.name == "claude" { env::var_os("CLAUDE_PROJECT_DIR").map(PathBuf::from) } else { None };
    let folder = match project {
        Some(path) => path.is_absolute().then_some(path),
        // Claude's sandbox can hide the process tree.
        None if client.name == "claude" && pid.is_none() => Some(destination.clone()),
        None => pid.and_then(|pid| fs::read_link(format!("/proc/{pid}/cwd")).ok()),
    };
    let source = match folder.and_then(|path| checkout(&path).ok()) {
        Some((root, git)) if git == common => root,
        // The agy process can live outside the repository of its hooks.
        // Only the destination remains eligible in that case.
        _ if client.name == "agy" => destination.clone(),
        _ => return Ok(unavailable("session-unconfirmed")),
    };
    let mut found = recorded(&source, client.name, caller)?;
    // agy hooks carry their own cwd. Check only the two participating
    // worktrees, prefer an exact call and refuse equally strong matches.
    if client.name == "agy" && source != destination {
        if let Some(here) = recorded(&destination, client.name, caller)? {
            found = match found {
                None => Some(here),
                Some(there) if there.start.is_some() == here.start.is_some() =>
                    return Ok(unavailable("session-unconfirmed")),
                Some(there) => Some(if here.start.is_some() { here } else { there }),
            };
        }
    }
    let Some(Evidence { journal, head, start }) = found else { return Ok(unavailable("session-unconfirmed")) };
    let mut answer = json!({
        "version": 1, "basis": "observed-session", "client": client.name,
        "journal": journal, "head": head, "session": session,
    });
    let Some(call) = caller.call else {
        answer["gap"] = "call-unavailable".into();
        return Ok(answer);
    };
    let Some(start) = start else {
        answer["gap"] = "call-unconfirmed".into();
        return Ok(answer);
    };
    // A child thread shares its parent's conversation. Without its
    // own hook handle the call must not close the parent's interval.
    if client.name == "codex" && start.agent.is_none()
        && env::var_os("CODEX_THREAD_ID").is_some_and(|thread| Some(thread) != env::var_os("CODEX_SESSION_ID")) {
        answer["gap"] = "call-unconfirmed".into();
        return Ok(answer);
    }
    answer["basis"] = "observed-call".into();
    answer["head"] = start.head.into();
    answer["call"] = json!(call);
    answer["launch"] = json!(start.launch);
    answer["offset"] = start.offset.into();
    if let Some(agent) = start.agent { answer["agent"] = json!(agent); }
    if let Some(turn) = start.turn { answer["turn"] = json!(turn); }
    if start.incomplete { answer["gap"] = "launch-incomplete".into(); }
    else if start.turn.is_none() { answer["gap"] = "turn-unavailable".into(); }
    Ok(answer)
}

pub(super) fn run() -> Result<()> {
    let answer = capture().unwrap_or_else(|_| unavailable("unavailable"));
    writeln!(io::stdout().lock(), "{answer}")?;
    Ok(())
}

#[test]
fn a_tool_start_needs_its_own_launch_and_client() {
    let launch = Invocation { id: Id(1), session: Id(2), at_ms: 0, base: None, instructions: None, outcome: None, gap: false };
    let mut event = Event {
        source: "hook/codex".into(), key: "k/start".into(), kind: "ToolStarted".into(), version: 1,
        occurred: None, inputs: vec![launch.id], data: Default::default(),
    };
    let check = |event: &Event| owned(event, "hook/codex", launch.session, &launch);
    assert!(check(&event));
    assert!(!owned(&event, "hook/agy", launch.session, &launch));
    assert!(!owned(&event, "hook/codex", Id(3), &launch));
    event.inputs = vec![Id(4)];
    assert!(!check(&event));
    event.inputs = vec![launch.id];
    event.kind = "ToolFinished".into();
    assert!(!check(&event));
}
