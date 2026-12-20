//! A caller can explicitly associate one exec stream with a recorded start.
//! The factory's live observer makes a different claim about the same tools.
use super::{commit, session_input, Event, Export, Literal};
use crate::Result;
use itl_local::Store;
use itl_standard::Id;
use serde_json::{Map, Value};
use std::{collections::HashMap, io::{self, Read, Write}};

const IMPORT: &str = "codex-exec";
const CLIENT: &str = "agent-client/codex";

fn tool(value: Option<&Value>) -> Option<&'static str> {
    const TOOLS: [&str; 5] = ["command_execution", "mcp_tool_call", "collab_tool_call", "web_search", "file_change"];
    let name = value?.as_str()?;
    TOOLS.into_iter().find(|&t| t == name)
}

fn status(value: Option<&Value>) -> Option<&'static str> {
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

struct Call {
    name: &'static str,
    start: Option<Id>,
    finish: Option<Id>,
    status: Option<&'static str>,
    exit: Option<i64>,
}

#[derive(Default)]
struct Turn {
    attempt: Option<String>,
    outcome: Option<&'static str>,
    calls: Vec<Call>,
    open: HashMap<Id, usize>,
}

impl Turn {
    fn item(&mut self, row: &Export, opening: bool) {
        let e = &row.event;
        let Some(name) = tool(e.data.get("tool")) else { return };
        let mut call = Call { name, start: None, finish: None, status: None, exit: None };
        if opening {
            self.open.insert(row.id, self.calls.len());
            call.start = Some(row.id);
        } else {
            call.finish = Some(row.id);
            call.status = status(e.data.get("status"));
            call.exit = e.data.get("exit").and_then(Value::as_i64);
            if let [_, start] = e.inputs.as_slice() {
                if let Some(&i) = self.open.get(start) {
                    if self.calls[i].name == name {
                        self.open.remove(start);
                        call.start = Some(*start);
                        self.calls[i] = call;
                        return;
                    }
                }
            }
        }
        self.calls.push(call);
    }
}

#[derive(Clone, Copy)]
enum Stage { Selection, Supplied, Bound, Imported }

#[derive(Default)]
pub struct Turns {
    turns: HashMap<Id, Vec<Turn>>,
    owners: HashMap<Id, (Id, usize, Stage)>,
}

impl Turns {
    // Use the same pass over the application packs as direct session references.
    // Resolve the factory's physical attempts by first input, never by proximity.
    pub(super) fn observe(&mut self, store: &Store, session: Id, row: &Export) {
        let event = &row.event;
        let source = event.source.as_str();
        if event.version != 1 || !matches!(source, IMPORT | CLIENT) { return; }
        let Some(&parent) = event.inputs.first() else { return };
        let kind = event.kind.as_str();
        let data = &event.data;
        let attempt = data.get("attempt").and_then(Value::as_str).filter(|s| !s.is_empty());
        if matches!((source, kind), (IMPORT, "TurnImported") | (CLIENT, "ContextSelected")) {
            if session_input(store, parent) != Some(("invocation", session)) { return; }
            let mut turn = Turn::default();
            let stage = if source == IMPORT {
                if event.key != parent.to_string() || data.get("basis").and_then(Value::as_str) != Some("declared") { return; }
                turn.outcome = status(data.get("outcome"));
                Stage::Imported
            } else {
                if attempt.is_none() || data.get("invocation").and_then(Value::as_str) != Some(&parent.to_string()) { return; }
                turn.attempt = attempt.map(str::to_owned);
                Stage::Selection
            };
            let turns = self.turns.entry(parent).or_default();
            self.owners.insert(row.id, (parent, turns.len(), stage));
            turns.push(turn);
            return;
        }
        let Some(&(start, i, stage)) = self.owners.get(&parent) else { return };
        let turn = &mut self.turns.get_mut(&start).unwrap()[i];
        if (source == CLIENT) != turn.attempt.is_some() || attempt != turn.attempt.as_deref() { return; }
        match (stage, kind) {
            (Stage::Selection, "ContextSupplied") => { self.owners.insert(row.id, (start, i, Stage::Supplied)); }
            (Stage::Supplied, "ThreadBound") => { self.owners.insert(row.id, (start, i, Stage::Bound)); }
            (Stage::Selection, "LaunchFailed") => turn.outcome = Some("launch failed"),
            (Stage::Supplied | Stage::Bound, "ClientAttempt") => {
                turn.outcome = match data.get("outcome").and_then(Value::as_str) {
                    Some("success") => Some("success"),
                    Some("error_no_result") => Some("no result"),
                    Some("error_cancelled") => Some("cancelled"),
                    Some("error_mismatched_thread" | "error_during_execution" | "error_authentication") => Some("failed"),
                    _ => None,
                };
            }
            (Stage::Imported | Stage::Supplied | Stage::Bound, "ToolStarted" | "ToolFinished") =>
                turn.item(row, kind == "ToolStarted"),
            _ => {}
        }
    }

    pub fn render(&self, out: &mut impl Write, invocation: Id, session: Id, all: bool, suffix: &str) -> io::Result<()> {
        for turn in self.turns.get(&invocation).into_iter().flatten() {
            let source = if turn.attempt.is_some() { "client adapter" } else { "declared import" };
            let outcome = turn.outcome.unwrap_or("outcome unknown");
            writeln!(out, "    Codex turn ({source})  {outcome}  ·  tool entries {}", turn.calls.len())?;
            let limit = if all { turn.calls.len() } else { 3 };
            for call in turn.calls.iter().take(limit) {
                let state = call.status.unwrap_or(if call.finish.is_none() { "no recorded finish" } else { "finished" });
                write!(out, "      {}  {state}", call.name)?;
                if let Some(code) = call.exit { write!(out, "  exit {code}")?; }
                if call.start.is_none() { write!(out, "  no recorded start")?; }
                let id = call.finish.or(call.start).unwrap();
                writeln!(out, "  → itl events inspect {id}{suffix}")?;
            }
            if turn.calls.len() > limit {
                writeln!(out, "      See all tools  → itl show {session} --tools{suffix}")?;
            }
        }
        Ok(())
    }
}
