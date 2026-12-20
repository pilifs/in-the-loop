//! A caller can explicitly associate one exec stream with a recorded start.
//! The factory's live observer makes a different claim about the same tools.
use super::{commit, Event, Literal};
use crate::Result;
use itl_standard::Id;
use serde_json::{Map, Value};
use std::{collections::HashMap, io::{self, Read, Write}};

pub(super) const IMPORT: &str = "codex-exec";

pub(super) fn tool(value: Option<&Value>) -> Option<&'static str> {
    const TOOLS: [&str; 5] = ["command_execution", "mcp_tool_call", "collab_tool_call", "web_search", "file_change"];
    let name = value?.as_str()?;
    TOOLS.into_iter().find(|&t| t == name)
}

pub(super) fn status(value: Option<&Value>) -> Option<&'static str> {
    match value?.as_str()? {
        "completed" => Some("completed"),
        "failed" => Some("failed"),
        "cancelled" => Some("cancelled"),
        _ => None,
    }
}

fn event(key: String, kind: &str, parent: Id) -> Event {
    Event {
        source: IMPORT.into(), key, kind: kind.into(), version: 1, occurred: None,
        inputs: vec![parent], data: Map::new(),
    }
}

fn parse(invocation: Id, bytes: &[u8]) -> Result<Vec<Event>> {
    // One immutable edition per invocation. A different input, even a
    // longer prefix of the same stream, must never splice two tool lists.
    let mut root = event(invocation.to_string(), "TurnImported", invocation);
    let parent = root.id()?;
    let mut pending = HashMap::new();
    let mut rows = vec![];
    let mut lines = 0;
    let mut thread = false;
    let mut started = false;
    let mut outcome = None;
    for raw in bytes.split_inclusive(|&b| b == b'\n') {
        lines += 1;
        if raw.len() > 2 * 1024 * 1024 {
            return Err(format!("Codex line {lines} exceeds 2 MiB").into());
        }
        // Never include a parser diagnostic or a value from the input in an error.
        let invalid = || format!("expected one Codex exec JSON turn, check line {lines}");
        let Literal(row) = serde_json::from_slice(raw).map_err(|_| invalid())?;
        let kind = row["type"].as_str().ok_or_else(invalid)?;
        if outcome.is_some() { return Err(invalid().into()); }
        match kind {
            "thread.started" if !thread && !started => thread = true,
            "turn.started" if !started => started = true,
            "turn.completed" if started => outcome = Some("completed"),
            "turn.failed" if started => outcome = Some("failed"),
            "thread.started" | "turn.started" | "turn.completed" | "turn.failed" => return Err(invalid().into()),
            "item.started" | "item.completed" => {
                if !started { return Err(invalid().into()); }
                let item = &row["item"];
                item["type"].as_str().ok_or_else(invalid)?;
                let Some(name) = tool(item.get("type")) else { continue };
                if rows.len() >= itl_local::MAX_RECORDS - 2 {
                    return Err("at most 4094 Codex tool observations per turn".into());
                }
                let opening = kind == "item.started";
                let mut obs = event(format!("{invocation}/{lines}"),
                                    if opening { "ToolStarted" } else { "ToolFinished" }, parent);
                obs.data.insert("tool".into(), name.into());
                obs.data.insert("line".into(), lines.into());
                let handle = item["id"].as_str().filter(|s| !s.is_empty()).map(|s| (name, s.to_owned()));
                if opening {
                    if let Some(key) = handle {
                        // Overlapping IDs are ambiguous for the rest of the turn.
                        pending.entry(key).and_modify(|v| *v = None).or_insert(Some(obs.id()?));
                    }
                } else {
                    if let Some(key) = handle {
                        if let Some(Some(start)) = pending.get(&key) {
                            obs.inputs.push(*start);
                            pending.remove(&key);
                        }
                    }
                    if let Some(value) = status(item.get("status")) {
                        obs.data.insert("status".into(), value.into());
                    }
                    if let Some(code) = item["exit_code"].as_i64() {
                        obs.data.insert("exit".into(), code.into());
                    }
                }
                rows.push(obs);
            }
            // In particular, a transient error can precede a completed turn.
            _ => {}
        }
    }
    if !started { return Err("missing Codex turn.started".into()); }
    root.data.insert("basis".into(), "declared".into());
    root.data.insert("sha256".into(), itl_engine::digest_hex(itl_engine::sha256(bytes)).into());
    root.data.insert("lines".into(), lines.into());
    root.data.insert("outcome".into(), outcome.unwrap_or("unknown").into());
    rows.insert(0, root);
    Ok(rows)
}

pub(super) fn import(invocation: Id) -> Result<()> {
    const MAX: u64 = 32 * 1024 * 1024;
    // Drain the producer before taking the writer lock. A pipe from itl run
    // may still need to record its start or completion in the same worktree.
    let mut input = io::stdin().lock();
    let mut bytes = Vec::new();
    input.by_ref().take(MAX + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX {
        io::copy(&mut input, &mut io::sink())?;
        return Err("Codex stream exceeds 32 MiB".into());
    }
    let rows = parse(invocation, &bytes)?;
    drop(bytes);
    let id = rows[0].id()?;
    let root = itl_adapters::git::root(&std::env::current_dir()?)?;
    let added = commit(&root, rows, Some(invocation))?;
    writeln!(io::stdout().lock(), "{} new events  ·  declared Codex turn {id}  → itl events --from {id}", added.len())?;
    Ok(())
}
