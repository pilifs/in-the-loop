//! An imported turn is a declaration. Only the live host can pin a verified
//! checkpoint to one invocation. Actions must name a specific open command
//! in that same invocation. Neither the selection nor the session suffices.
pub(crate) mod jobs;
mod seal;

use super::{entries, hooks, identity, Event, APP_SCOPE};
use crate::Result;
use itl_engine::journal::sha256_hex;
use itl_local::{agents::checkout, Known, Lookup, Store, APPLICATION};
use itl_standard::Id;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{env, fs, path::PathBuf};

pub(super) use seal::checkpoint;
pub(crate) use seal::resolve;
const INVALID: &str = "unconfirmed worker tool";
const PROOF: &str = "worker/checkpoint";

fn digest(text: &str) -> bool {
    text.len() == 64 && text.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

// Require the actual enclosing launcher, including the worktree. Environment
// variables alone survive a background process or travel through a service.
fn wrapper() -> Result<(PathBuf, Id, Id, String)> {
    let (root, _) = checkout(&env::current_dir()?)?;
    let exe = env::current_exe()?;
    let cli = PathBuf::from(env::var_os("ITL_EVENT_CLI").ok_or(INVALID)?);
    if hooks::switched_off() || cli != exe || exe.starts_with(&root) || env::var_os("ITL_EVENT_NATIVE").is_some()
        || env::var_os("ITL_WRITER_SERVICE").is_some() { return Err(INVALID.into()); }
    for (name, pid) in hooks::parents().take(64) {
        if hooks::CLIENTS.iter().any(|client| client.name == name) { break; }
        if fs::read_link(format!("/proc/{pid}/exe")).is_ok_and(|path| path == exe) {
            if checkout(&fs::read_link(format!("/proc/{pid}/cwd"))?)?.0 != root { break; }
            return Ok((root, env::var("ITL_EVENT_INVOCATION")?.parse()?,
                env::var("ITL_EVENT_SESSION")?.parse()?, env::var("ITL_EVENT_START")?));
        }
    }
    Err(INVALID.into())
}

fn active(store: &Lookup, launch: Id, session: Id, head: &str) -> Result<()> {
    let step = store.invocation(launch)?.ok_or(INVALID)?;
    if step.session != session || step.outcome.is_some() || step.gap
        || store.position(launch)?.ok_or(INVALID)?.1.sha256 != head {
        return Err(INVALID.into());
    }
    Ok(())
}

pub(super) fn action(id: Id, head: &str) -> Option<(Id, Id)> {
    let tool = env::var("ITL_EVENT_INPUT").ok()?.parse().ok()?;
    let (_, launch, session, start) = wrapper().ok()?;
    (launch == id && start == head).then_some((session, tool))
}

fn fact(store: &Lookup, id: Id, cause: Id, kind: &str) -> Result<(u64, Event)> {
    let row = store.attachment(id)?.ok_or(INVALID)?;
    if row.topic != APPLICATION || row.cause != cause { return Err(INVALID.into()); }
    let event = entries(store)(id, row.sha256)?.event;
    if event.version != 1 || event.kind != kind || event.id()? != id { return Err(INVALID.into()); }
    Ok((row.offset, event))
}

struct Start {
    client: &'static str,
    attempt: Id,
    binding: Id,
    call: String,
    turn: String,
    offset: u64,
}

fn uuid(id: Id) -> String {
    let s = id.to_string();
    format!("{}-{}-{}-{}-{}", &s[..8], &s[8..12], &s[12..16], &s[16..20], &s[20..])
}

fn command(event: &Event, attempt: Id, source: &str) -> bool {
    let Some(pos) = event.data.get("position").and_then(Value::as_u64) else { return false; };
    pos > 0 && event.source == source && event.key == format!("{attempt}/{pos}")
        && event.data.get("attempt") == Some(&json!(attempt))
        && event.data.get("tool").and_then(Value::as_str) == Some("command_execution")
}

fn opening(store: &Lookup, launch: Id, start: Id) -> Result<Start> {
    let (offset, tool) = fact(store, start, APP_SCOPE, "ToolStarted")?;
    let (client, via) = match tool.source.as_str() {
        "agent-client/opencode" => ("opencode", "http"),
        "agent-client/pi" => ("pi", "rpc"),
        _ => return Err(INVALID.into()),
    };
    let attempt: Id = tool.data.get("attempt").and_then(Value::as_str).ok_or(INVALID)?.parse()?;
    let call = tool.data.get("workerCall").and_then(Value::as_str).filter(|s| digest(s)).ok_or(INVALID)?;
    let key = |suffix: &str| identity(&tool.source, &format!("{attempt}/{suffix}"));
    let (selection, supplied, binding) = (key("selection"), key(via), key("binding"));
    let (at, selected) = fact(store, selection, APP_SCOPE, "ContextSelected")?;
    let (sent, delivery) = fact(store, supplied, APP_SCOPE, "ContextSupplied")?;
    let (bound, thread) = fact(store, binding, APP_SCOPE, "ThreadBound")?;
    let first = store.position(launch)?.ok_or(INVALID)?.1;
    let step = store.invocation(launch)?.ok_or(INVALID)?;
    let trace = selected.data.get("session").and_then(Value::as_str).ok_or(INVALID)?;
    let canonical = |s: &str| s.len() == 36 && s.replace('-', "").parse::<Id>().is_ok_and(|id| uuid(id) == s);
    if !canonical(trace) || !thread.data.get("thread").and_then(Value::as_str).is_some_and(canonical)
        || first.next > at || at >= sent || sent >= bound || bound >= offset
        || [&selected, &delivery, &thread].iter().any(|e| e.source != tool.source || e.data.get("attempt") != Some(&json!(attempt)))
        || selected.inputs.first() != Some(&launch) || selected.data.get("invocation") != Some(&json!(launch))
        || selected.data.contains_key("launch") || selected.data.contains_key("legBinding")
        || selected.data.get("model").and_then(Value::as_str) != Some("fixture/local")
        || selected.data.get("effort").and_then(Value::as_str) != Some("low")
        || selected.data.get("number").and_then(Value::as_u64).is_none_or(|number| number == 0)
        || selected.data.get("resume").is_some_and(|r| !r.is_null() && Some(r) != thread.data.get("thread"))
        || selected.data.get("itlSession").is_some_and(|s| *s != json!(step.session))
        || !selected.data.get("promptSha256").and_then(Value::as_str).is_some_and(digest)
        || delivery.data.get("promptSha256") != selected.data.get("promptSha256")
        || delivery.data.get("via").and_then(Value::as_str) != Some(via) || delivery.inputs != [selection]
        || thread.inputs != [supplied] || tool.inputs != [binding] || !command(&tool, attempt, &tool.source) {
        return Err(INVALID.into());
    }
    let turn = sha256_hex(&serde_json::to_vec(&("worker turn", trace, uuid(attempt)))?);
    Ok(Start { client, attempt, binding, call:call.into(), turn, offset })
}

fn started(store: &Lookup, launch: Id, start: Id) -> Result<Start> {
    let tool = opening(store, launch, start)?;
    let source = format!("agent-client/{}", tool.client);
    if store.invocation(launch)?.is_none_or(|s| s.outcome.is_some() || s.gap)
        || store.knows(identity(PROOF, &launch.to_string()))?
        || store.knows(identity(&source, &format!("{}/result", tool.attempt)))?
        || store.knows(identity(&source, &format!("{}/interruption", tool.attempt)))? {
        return Err(INVALID.into());
    }
    Ok(tool)
}

// This is only an action-side pointer. Do not report an origin until the
// independent host checkpoint and imported pair have both arrived.
#[derive(Serialize, Deserialize)]
pub(crate) struct Pending {
    pub client: String,
    pub journal: String,
    pub head: String,
    pub offset: u64,
    pub session: Id,
    pub launch: Id,
    pub attempt: Id,
    pub call: Id,
}

pub(super) fn capture() -> Result<Value> {
    let call = env::var("ITL_EVENT_INPUT")?.parse()?;
    let (root, launch, session, head) = wrapper()?;
    let path = Store::location(&root)?;
    let journal = path.file_name().and_then(|name| name.to_str()).ok_or(INVALID)?;
    let store = Lookup::inspect(&root, journal)?.ok_or(INVALID)?;
    active(&store, launch, session, &head)?;
    let tool = started(&store, launch, call)?;
    let tip = store.head().ok_or(INVALID)?;
    Ok(json!({"version":1,"basis":"worker-start","journal":journal,"head":tip.sha256,"offset":tip.next,
        "client":tool.client,"attempt":tool.attempt,"session":session,"launch":launch,"call":call}))
}
