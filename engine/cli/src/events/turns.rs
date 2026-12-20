//! Tool activity reported on stdout, declared by import or observed by the factory.
use super::{agy, claude, codex, stream::status, Export};
use itl_local::Store;
use itl_standard::Id;
use serde_json::Value;
use std::{collections::HashMap, io::{self, Write}};

const CODEX: &str = "agent-client/codex";
const AGY: &str = "agent-client/agy";

struct Call {
    name: &'static str,
    start: Option<Id>,
    finish: Option<Id>,
    status: Option<&'static str>,
    exit: Option<i64>,
}

#[derive(Default)]
struct Turn {
    source: &'static str,
    attempt: Option<String>,
    stdout: Option<Id>,
    outcome: Option<&'static str>,
    result: Option<Id>,
    interruption: Option<(&'static str, Id)>,
    supplied: bool,
    bound: bool,
    exit: Option<i64>,
    calls: Vec<Call>,
    skipped_foreign: u64,
    open: HashMap<Id, usize>,
}

impl Turn {
    fn item(&mut self, row: &Export, opening: bool) {
        let e = &row.event;
        let name = e.data.get("tool");
        let name = if self.source == claude::IMPORT {
            let Some(name) = claude::tool(name) else { return };
            name
        } else if matches!(self.source, AGY | agy::IMPORT) {
            let Some(raw) = name.and_then(Value::as_str) else { return };
            let Some(name) = ["command_execution", "file_read", "file_change"].into_iter().find(|&t| t == raw)
                else { return };
            name
        } else {
            let Some(name) = codex::tool(name) else { return };
            name
        };
        let mut call = Call { name, start: None, finish: None, status: None, exit: None };
        if opening {
            self.open.insert(row.id, self.calls.len());
            call.start = Some(row.id);
        } else {
            call.finish = Some(row.id);
            call.status = status(e.data.get("status"));
            if matches!(self.source, CODEX | codex::IMPORT) { call.exit = e.data.get("exit").and_then(Value::as_i64); }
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
enum Stage { Selection, Supplied, Bound, Stream }

#[derive(Default)]
pub struct Turns {
    turns: HashMap<Id, Vec<Turn>>,
    unavailable: HashMap<Id, Id>,
    owners: HashMap<Id, (Id, usize, Stage)>,
}

impl Turns {
    // Use the same pass over the application packs as direct session references.
    // Resolve the factory's physical attempts by first input, never by proximity.
    pub(super) fn observe(&mut self, store: &Store, selected: Id, row: &Export) {
        let event = &row.event;
        if event.version != 1 { return; }
        let source = match event.source.as_str() {
            codex::IMPORT => codex::IMPORT, agy::IMPORT => agy::IMPORT, claude::IMPORT => claude::IMPORT,
            CODEX => CODEX, AGY => AGY, _ => return,
        };
        let Some(&parent) = event.inputs.first() else { return };
        let kind = event.kind.as_str();
        let data = &event.data;
        let attempt = data.get("attempt").and_then(Value::as_str).filter(|s| !s.is_empty());
        let provider = super::stream::IMPORTS.contains(&source);
        if (provider && matches!(kind, "TurnImported" | "TurnObserved" | "ToolCaptureFailed"))
            || (!provider && kind == "ContextSelected")
        {
            if store.view().invocation(parent).is_none_or(|r| r.id != selected && r.session != selected) { return; }
            if kind == "ToolCaptureFailed" {
                if row.stdout == Some(parent) { self.unavailable.insert(parent, row.id); }
                return;
            }
            let mut turn = Turn { source, stdout: row.stdout, ..Turn::default() };
            let stage = if provider {
                // An application-supplied basis alone cannot establish
                // that the foreground recorder observed this stream.
                let basis = match (kind, row.stdout) {
                    ("TurnImported", None) => "declared",
                    ("TurnObserved", Some(id)) if id == parent => "stdout",
                    _ => return,
                };
                if event.key != parent.to_string() || data.get("basis").and_then(Value::as_str) != Some(basis) { return; }
                turn.outcome = status(data.get("outcome"));
                if source == agy::IMPORT {
                    turn.skipped_foreign = data.get("skippedForeignSteps").and_then(Value::as_u64).unwrap_or(0);
                }
                turn.result = Some(row.id);
                Stage::Stream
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
        if source != turn.source || row.stdout != turn.stdout || attempt != turn.attempt.as_deref() { return; }
        // A factory result or observation stop closes this attempt. Standalone
        // stream roots declare the outcome before listing the tools.
        if !provider && (turn.result.is_some() || turn.interruption.is_some()) { return; }
        if matches!(kind, "ContextSupplied" | "ThreadBound" | "LaunchFailed" | "ClientAttempt")
            && event.inputs.len() != 1 { return; }
        if matches!(kind, "ClientAttempt" | "LaunchFailed") && data.get("outcome").is_some_and(|v| !v.is_string()) {
            return;
        }
        match (stage, kind) {
            (Stage::Selection, "ContextSupplied") if !turn.supplied => {
                turn.supplied = true;
                self.owners.insert(row.id, (start, i, Stage::Supplied));
            }
            (Stage::Supplied, "ThreadBound") if !turn.bound
                && data.get("thread").and_then(Value::as_str).is_some_and(|s| !s.is_empty()) => {
                turn.bound = true;
                self.owners.insert(row.id, (start, i, Stage::Bound));
            }
            (Stage::Selection, "LaunchFailed") if !turn.supplied => {
                turn.outcome = Some("launch failed");
                turn.result = Some(row.id);
            }
            (Stage::Supplied | Stage::Bound, "TurnObservationInterrupted")
                if event.inputs.len() == 1 && matches!(stage, Stage::Bound) == turn.bound
                    && data.get("reason").and_then(Value::as_str) == Some("unconfirmed-identity")
                    && event.key.strip_suffix("/interruption") == attempt => {
                let stage = match data.get("stage").and_then(Value::as_str) {
                    Some("init") => "init", Some("step") => "step", Some("result") => "result",
                    _ => return,
                };
                turn.interruption = Some((stage, row.id));
            }
            (Stage::Supplied | Stage::Bound, "ClientAttempt") => {
                turn.result = Some(row.id);
                turn.exit = data.get("exit").and_then(Value::as_i64);
                turn.outcome = match data.get("outcome").and_then(Value::as_str) {
                    Some("success") => Some("success"),
                    Some("error_no_result") => Some("no result"),
                    Some("error_cancelled") => Some("cancelled"),
                    Some("error_mismatched_thread" | "error_during_execution" | "error_authentication") => Some("failed"),
                    _ => None,
                };
            }
            (Stage::Stream | Stage::Supplied | Stage::Bound, "ToolStarted" | "ToolFinished") =>
                turn.item(row, kind == "ToolStarted"),
            _ => {}
        }
    }

    pub fn render(&self, out: &mut impl Write, invocation: Id, all: bool, suffix: &str) -> io::Result<()> {
        if let Some(id) = self.unavailable.get(&invocation) {
            writeln!(out, "    tool capture unavailable  → itl events inspect {id}{suffix}")?;
        }
        for turn in self.turns.get(&invocation).into_iter().flatten() {
            let client = match turn.source {
                AGY | agy::IMPORT => "agy", claude::IMPORT => "Claude", _ => "Codex",
            };
            let source = if turn.attempt.is_some() { "client adapter" }
                else if turn.stdout.is_some() { "observed stdout" } else { "declared import" };
            let outcome = turn.outcome.unwrap_or("outcome unknown");
            write!(out, "    {client} turn ({source})  {outcome}  ·  tool entries {}", turn.calls.len())?;
            if turn.skipped_foreign != 0 {
                write!(out, "  ·  other conversation tool updates skipped {}", turn.skipped_foreign)?;
            }
            if let Some(code) = turn.exit { write!(out, "  ·  child exit {code}")?; }
            if let Some(result) = turn.result { write!(out, "  → itl events inspect {result}{suffix}")?; }
            writeln!(out)?;
            if let Some((stage, id)) = turn.interruption {
                writeln!(out, "      observation stopped at {stage} · client identity unconfirmed  → itl events inspect {id}{suffix}")?;
                if !turn.bound && !turn.calls.is_empty() {
                    writeln!(out, "      tools observed on the process only, no confirmed conversation")?;
                }
            }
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
                writeln!(out, "      See all tools  → itl show {invocation} --tools{suffix}")?;
            }
        }
        Ok(())
    }
}
