//! The Factory Codex adapter records one selection per physical attempt.
//! It flushes the thread binding before the tool batch. Neither event proves
//! which tool ran this command, even if a tool ID reached its environment.
use super::{entries, handle, hooks, Event};
use crate::{events::{identity, APP_SCOPE}, Result};
use itl_local::{agents::checkout, Known, Lookup, Store, APPLICATION};
use itl_standard::Id;
use serde_json::{json, Value};
use std::{env, path::PathBuf};

const CODEX: &str = "agent-client/codex";

fn fact(store: &Lookup, id: Id, kind: &str) -> Result<(u64, Event)> {
    let row = store.attachment(id)?.ok_or("missing managed observation")?;
    if row.topic != APPLICATION || row.cause != APP_SCOPE { return Err("wrong observation scope".into()); }
    let event = entries(store)(id, row.sha256)?.event;
    if event.version != 1 || event.kind != kind { return Err("wrong managed observation".into()); }
    Ok((row.offset, event))
}

fn leg(store: &Lookup, selected: &Event, at: u64) -> Result<()> {
    let Some(id) = handle(selected, "legBinding")? else { return Ok(()) };
    let (before, leg) = fact(store, id, "AgentLegBound")?;
    let repo = leg.data.get("repository").and_then(Value::as_str).ok_or("missing repository")?;
    let run = leg.data.get("run").and_then(Value::as_str).filter(|s| !s.is_empty()).ok_or("missing run")?;
    // The controller can omit an optional phase that the client records as null.
    let phase = leg.data.get("phase").filter(|v| !v.is_null());
    if before >= at || !selected.inputs[1..].contains(&id) || leg.source != format!("writer-run/{repo}")
        || leg.data.get("command").and_then(Value::as_str) != Some(leg.key.as_str())
        || ["session", "run"].iter().any(|&key| selected.data.get(key) != leg.data.get(key))
        || phase.is_some_and(|v| !v.is_string()) || selected.data.get("phase").filter(|v| !v.is_null()) != phase {
        return Err("another controller leg".into());
    }
    // Same identity as writer_ledger.fact_document and client_events.active_leg.
    // Stay within the common subset of the two canonical JSON encodings.
    let parts = [repo, "AgentLegEnded", &format!("run/{run}"), &leg.key];
    if parts.iter().any(|s| s.is_empty() || !s.bytes().all(|b| b.is_ascii_graphic())) {
        return Err("invalid leg identity".into());
    }
    let key = itl_engine::journal::sha256_hex(&serde_json::to_vec(&parts)?);
    if store.knows(identity(&format!("writer/{repo}"), &key))? { return Err("closed controller leg".into()); }
    Ok(())
}

pub(super) fn capture() -> Result<Value> {
    let (root, _) = checkout(&env::current_dir()?)?;
    let wrapper = PathBuf::from(env::var_os("ITL_EVENT_CLI").ok_or("missing wrapper")?);
    let caller = hooks::asker()?.ok_or("no client")?;
    if caller.client.name != "codex" || !caller.launched_by(&wrapper, &root)
        || env::var_os("CODEX_THREAD_ID").is_some_and(|id| id != caller.conversation.as_str()) {
        return Err("not the managed Codex process".into());
    }
    let launch = env::var("ITL_EVENT_INVOCATION")?.parse::<Id>()?;
    let wrapper_session = env::var("ITL_EVENT_SESSION")?.parse::<Id>()?;
    let start = env::var("ITL_EVENT_START")?;
    let selection = env::var("ITL_EVENT_INPUT")?.parse::<Id>()?;
    let dir = Store::location(&root)?;
    let journal = dir.file_name().and_then(|name| name.to_str()).ok_or("missing journal")?;
    let store = Lookup::inspect(&root, journal)?.ok_or("no launch journal")?;
    let step = store.invocation(launch)?.ok_or("missing launch")?;
    let (_, first) = store.position(launch)?.ok_or("unknown launch position")?;
    if first.sha256 != start || step.session != wrapper_session || step.gap || step.outcome.is_some() {
        return Err("wrong or finished launch".into());
    }

    let (at, selected) = fact(&store, selection, "ContextSelected")?;
    let attempt = handle(&selected, "attempt")?.ok_or("missing attempt")?;
    let name = |suffix: &str| identity(CODEX, &format!("{attempt}/{suffix}"));
    if at < first.next || selected.source != CODEX || selection != name("selection")
        || selected.inputs.first() != Some(&launch) || handle(&selected, "invocation")? != Some(launch)
        || selected.data.contains_key("launch") || handle(&selected, "itlSession")?.is_some_and(|id| id != wrapper_session)
        || selected.data.get("session").and_then(Value::as_str).is_none_or(str::is_empty)
        || selected.data.get("resume").is_some_and(|v| !v.is_null() && v.as_str() != Some(caller.conversation.as_str()))
        || store.knows(name("result"))? || store.knows(name("interruption"))? {
        return Err("invalid or closed selection".into());
    }
    leg(&store, &selected, at)?;

    let (supplied, binding) = (name("argv"), name("binding"));
    let (sent, delivery) = fact(&store, supplied, "ContextSupplied")?;
    let (offset, bound) = fact(&store, binding, "ThreadBound")?;
    let (_, head) = store.position(binding)?.ok_or("unknown binding position")?;
    let digest = selected.data.get("promptSha256").and_then(Value::as_str).ok_or("missing prompt digest")?;
    if sent <= at || offset <= sent || delivery.source != CODEX || bound.source != CODEX
        || handle(&delivery, "attempt")? != Some(attempt) || handle(&bound, "attempt")? != Some(attempt)
        || delivery.inputs != [selection] || bound.inputs != [supplied]
        || delivery.data.get("via").and_then(Value::as_str) != Some("argv")
        || digest.len() != 64 || !digest.bytes().all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
        || delivery.data.get("promptSha256").and_then(Value::as_str) != Some(digest)
        || bound.data.get("thread").and_then(Value::as_str) != Some(caller.conversation.as_str()) {
        return Err("unconfirmed delivery or thread".into());
    }
    Ok(json!({
        "version": 1, "basis": "managed-attempt", "client": "codex", "gap": "turn-unavailable",
        "journal": journal, "head": head.sha256, "offset": offset, "launch": launch, "start": start,
        "session": hooks::session("codex", &caller.conversation), "wrapper_session": wrapper_session,
        "attempt": attempt, "selection": selection, "supplied": supplied, "binding": binding,
    }))
}
