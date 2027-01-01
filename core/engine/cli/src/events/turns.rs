//! Tool activity reported on stdout, declared by import or observed by the factory.
mod summary;
use super::{agy, claude, codex, hooks, opencode, pi, stream::status, usage::Usage, Export};
use itl_local::Store;
use itl_standard::{Id, Invocation, Outcome};
use serde::Serialize;
use serde_json::Value;
use std::{collections::HashMap, io::{self, Write}};

const CODEX: &str = "agent-client/codex";
const AGY: &str = "agent-client/agy";

#[derive(Serialize)]
struct Call {
    #[serde(rename = "tool")]
    name: &'static str,
    start: Option<Id>,
    finish: Option<Id>,
    finish_offset: Option<u64>,
    status: Option<&'static str>,
    exit: Option<i64>,
}

#[derive(Serialize)]
struct Interruption {
    stage: &'static str,
    event: Id,
}

#[derive(Default, Serialize)]
struct Turn {
    basis: &'static str,
    selection: Option<Id>,
    source: &'static str,
    /// Of a subagent whose client gives it turns of its own.
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    subagent: bool,
    #[serde(skip)]
    attempt: Option<String>,
    #[serde(skip)]
    stdout: Option<Id>,
    outcome: Option<&'static str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    usage: Option<Usage>,
    #[serde(skip_serializing_if = "Option::is_none")]
    operation: Option<&'static str>,
    result: Option<Id>,
    #[serde(skip_serializing_if = "Option::is_none")]
    init_line: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    result_line: Option<u64>,
    interruption: Option<Interruption>,
    supplied: Option<Id>,
    binding: Option<Id>,
    exit: Option<i64>,
    #[serde(rename = "tools")]
    calls: Vec<Call>,
    #[serde(rename = "skipped_foreign_steps")]
    skipped_foreign: u64,
    #[serde(skip)]
    open: HashMap<Id, usize>,
}

fn worker_operation(value: Option<&Value>) -> Option<&'static str> {
    match value?.as_str()? {
        "prompt" => Some("prompt"),
        "compact" => Some("compact"),
        _ => None,
    }
}

impl Turn {
    // One stream root still owns every tool. Resolve each line against
    // explicit, nonoverlapping ranges, including turns with no tools.
    fn stream_turns(&self, parts: &Value, lines: u64) -> Option<Vec<Self>> {
        let parts = parts.as_array()?;
        if !(2..=itl_local::MAX_RECORDS).contains(&parts.len()) { return None; }
        let mut previous = 0;
        parts.iter().map(|part| {
            let init = part.get("initLine")?.as_u64()?;
            let result = match part.get("resultLine")? {
                Value::Null => None,
                n => Some(n.as_u64()?),
            };
            if init <= previous || init > lines || result.is_some_and(|r| r <= init || r > lines) {
                return None;
            }
            previous = result.unwrap_or(lines);
            Some(Self {
                source: self.source, basis: self.basis, stdout: self.stdout, result: self.result,
                init_line: Some(init), result_line: result,
                usage: if self.source == claude::IMPORT { None } else {
                    Some(serde_json::from_value(part.get("usage")?.clone()).ok()?)
                },
                operation: if self.source == claude::IMPORT { None } else { worker_operation(part.get("operation")) },
                outcome: result.and_then(|_| status(part.get("outcome"))), ..Self::default()
            })
        }).collect()
    }

    fn item(&mut self, row: &Export, opening: bool) {
        let e = &row.event;
        let name = e.data.get("tool");
        let agy = || name.and_then(Value::as_str).and_then(agy::category);
        let name = match self.source {
            claude::IMPORT | opencode::IMPORT | pi::IMPORT => claude::tool(name),
            AGY | agy::IMPORT => agy(),
            CODEX | codex::IMPORT => codex::tool(name),
            // The hook readers share one set of words.
            _ => claude::tool(name).or_else(agy),
        };
        let Some(name) = name else { return };
        let mut call = Call { name, start: None, finish: None, finish_offset: None, status: None, exit: None };
        if opening {
            self.open.insert(row.id, self.calls.len());
            call.start = Some(row.id);
        } else {
            call.finish = Some(row.id);
            call.finish_offset = Some(row.offset);
            call.status = status(e.data.get("status"));
            if matches!(self.source, CODEX | codex::IMPORT | opencode::IMPORT) {
                call.exit = e.data.get("exit").and_then(Value::as_i64);
            }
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
enum Stage { Selection, Supplied, Bound, Stream(usize) }

#[derive(Default)]
pub struct Turns {
    turns: HashMap<Id, Vec<Turn>>,
    unavailable: HashMap<Id, Id>,
    owners: HashMap<Id, (Id, usize, Stage)>,
    hooked: HashMap<(Id, String, String), usize>,
    hook_calls: HashMap<(Id, Id), usize>,
}

#[derive(Serialize)]
pub struct ToolDetails<'a> {
    capture_failure: Option<Id>,
    turns: &'a [Turn],
}

impl Turns {
    pub fn read(store: &Store, selected: impl Fn(&Invocation) -> bool) -> crate::Result<Self> {
        let mut turns = Self::default();
        super::visit(store, store.attachments(itl_local::APPLICATION), |row| {
            turns.observe(store, &selected, &row);
            Ok(())
        })?;
        Ok(turns)
    }

    pub fn details(&self, id: Id) -> ToolDetails<'_> {
        ToolDetails {
            capture_failure: self.unavailable.get(&id).copied(),
            turns: self.turns.get(&id).map_or(&[], Vec::as_slice),
        }
    }

    // Use the same pass over the application packs as direct session references.
    // Resolve the factory's physical attempts by first input, never by proximity.
    pub(super) fn observe(&mut self, store: &Store, selected: impl FnOnce(&Invocation) -> bool, row: &Export) {
        let event = &row.event;
        if event.version != 1 { return; }
        let source = match event.source.as_str() {
            codex::IMPORT => codex::IMPORT, agy::IMPORT => agy::IMPORT, claude::IMPORT => claude::IMPORT,
            opencode::IMPORT => opencode::IMPORT, pi::IMPORT => pi::IMPORT,
            CODEX => CODEX, AGY => AGY,
            _ => return if let Some(client) = row.hook(store) { self.hook(store, selected, row, client) },
        };
        let Some(&parent) = event.inputs.first() else { return };
        let kind = event.kind.as_str();
        let data = &event.data;
        let attempt = data.get("attempt").and_then(Value::as_str).filter(|s| !s.is_empty());
        let provider = super::stream::IMPORTS.contains(&source);
        if (provider && matches!(kind, "TurnImported" | "TurnObserved" | "ToolCaptureFailed"))
            || (!provider && kind == "ContextSelected")
        {
            if !store.view().invocation(parent).is_some_and(selected) { return; }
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
                turn.basis = basis;
                turn.outcome = status(data.get("outcome"));
                if matches!(source, opencode::IMPORT | pi::IMPORT) {
                    // Application events are untrusted. Only display typed numeric fields.
                    turn.usage = data.get("usage").and_then(|u| serde_json::from_value(u.clone()).ok());
                    if data.get("checkpoints") == Some(&Value::Bool(true)) {
                        turn.operation = worker_operation(data.get("operation"));
                    }
                }
                if source == agy::IMPORT {
                    turn.skipped_foreign = data.get("skippedForeignSteps").and_then(Value::as_u64).unwrap_or(0);
                }
                turn.result = Some(row.id);
                if matches!(source, claude::IMPORT | pi::IMPORT | opencode::IMPORT) {
                    if let Some(parts) = data.get("turns") {
                        let Some(lines) = data.get("lines").and_then(Value::as_u64) else { return };
                        let Some(parts) = turn.stream_turns(parts, lines) else { return };
                        let turns = self.turns.entry(parent).or_default();
                        self.owners.insert(row.id, (parent, turns.len(), Stage::Stream(parts.len())));
                        turns.extend(parts);
                        return;
                    }
                }
                Stage::Stream(1)
            } else {
                if attempt.is_none() || data.get("invocation").and_then(Value::as_str) != Some(&parent.to_string()) { return; }
                turn.basis = "client";
                turn.selection = Some(row.id);
                turn.attempt = attempt.map(str::to_owned);
                Stage::Selection
            };
            let turns = self.turns.entry(parent).or_default();
            self.owners.insert(row.id, (parent, turns.len(), stage));
            turns.push(turn);
            return;
        }
        let Some(&(start, i, stage)) = self.owners.get(&parent) else { return };
        let turns = self.turns.get_mut(&start).unwrap();
        let turn = match stage {
            Stage::Stream(n) if n > 1 => {
                let Some(line) = data.get("line").and_then(Value::as_u64) else { return };
                let parts = &mut turns[i..i + n];
                let index = parts.partition_point(|t| t.init_line < Some(line));
                if index == 0 { return; }
                let part = &mut parts[index - 1];
                if part.result_line.is_some_and(|end| line >= end) { return; }
                part
            }
            _ => &mut turns[i],
        };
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
            (Stage::Selection, "ContextSupplied") if turn.supplied.is_none() => {
                turn.supplied = Some(row.id);
                self.owners.insert(row.id, (start, i, Stage::Supplied));
            }
            (Stage::Supplied, "ThreadBound") if turn.binding.is_none()
                && data.get("thread").and_then(Value::as_str).is_some_and(|s| !s.is_empty()) => {
                turn.binding = Some(row.id);
                self.owners.insert(row.id, (start, i, Stage::Bound));
            }
            (Stage::Selection, "LaunchFailed") if turn.supplied.is_none() => {
                turn.outcome = Some("launch failed");
                turn.result = Some(row.id);
            }
            (Stage::Supplied | Stage::Bound, "TurnObservationInterrupted")
                if event.inputs.len() == 1 && matches!(stage, Stage::Bound) == turn.binding.is_some()
                    && data.get("reason").and_then(Value::as_str) == Some("unconfirmed-identity")
                    && event.key.strip_suffix("/interruption") == attempt => {
                let stage = match data.get("stage").and_then(Value::as_str) {
                    Some("init") => "init", Some("step") => "step", Some("result") => "result",
                    _ => return,
                };
                turn.interruption = Some(Interruption { stage, event: row.id });
            }
            (Stage::Supplied | Stage::Bound, "ClientAttempt") => {
                // The result can name the supply directly even if a sibling
                // binding was observed. Only a reference to that binding
                // qualifies this result, as in the factory's capture reader.
                if matches!(stage, Stage::Supplied) { turn.binding = None; }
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
            (Stage::Stream(_) | Stage::Supplied | Stage::Bound, "ToolStarted" | "ToolFinished") =>
                turn.item(row, kind == "ToolStarted"),
            _ => {}
        }
    }

    // A hook event names its launch first and its turn by a private handle. Group by that handle, so
    // the calls of parallel agents and a late result stay with the turn they belong to.
    fn hook(&mut self, store: &Store, selected: impl FnOnce(&Invocation) -> bool, row: &Export, client: &hooks::Client) {
        let event = &row.event;
        // Only in Claude Code do subagents work within the turn that started them.
        let subagent = client.name != "claude" && event.data.contains_key("agent");
        let outcome = match event.kind.as_str() {
            "PromptSubmitted" | "TurnStarted" | "ToolStarted" | "ToolFinished" => None,
            "TurnStopped" => Some("completed"),
            "SubagentStopped" if subagent => Some("completed"),
            "TurnFailed" => Some("failed"),
            "TurnInterrupted" => Some("cancelled"),
            _ => return,
        };
        let Some(&launch) = event.inputs.first() else { return };
        if !store.view().invocation(launch).is_some_and(selected) { return; }
        let turns = self.turns.entry(launch).or_default();
        // A command can end long after the turn that left it running. That is no turn of its own.
        if event.kind == "ToolFinished" {
            if let Some(index) = event.inputs.get(1).and_then(|start| self.hook_calls.remove(&(launch, *start))) {
                turns[index].item(row, false);
                return;
            }
        }
        // agy names no turn. It says when an agent starts one, and that lasts until the same agent starts another.
        let handle = |key| event.data.get(key).and_then(Value::as_str).unwrap_or_default().to_owned();
        let agent = if subagent { handle("agent") } else { String::new() };
        let key = (launch, agent, handle("turn"));
        let known = self.hooked.get(&key).copied().filter(|_| event.kind != "TurnStarted");
        let current = known.unwrap_or_else(|| {
            turns.push(Turn { source: client.source, basis: "hooks", subagent, ..Turn::default() });
            self.hooked.insert(key, turns.len() - 1);
            turns.len() - 1
        });
        if event.kind.starts_with("Tool") {
            let opening = event.kind == "ToolStarted";
            if opening { self.hook_calls.insert((launch, row.id), current); }
            turns[current].item(row, opening);
        }
        if outcome.is_some() { (turns[current].outcome, turns[current].result) = (outcome, Some(row.id)); }
    }

    pub fn render(&self, out: &mut impl Write, invocation: Id, all: bool, suffix: &str) -> io::Result<()> {
        if let Some(id) = self.unavailable.get(&invocation) {
            writeln!(out, "    tool capture unavailable  → itl events inspect {id}{suffix}")?;
        }
        let turns = self.turns.get(&invocation).map_or(&[][..], Vec::as_slice);
        // One conversation can have hundreds of turns.
        let earlier = if all || turns.iter().any(|turn| turn.basis != "hooks") { 0 } else { turns.len().saturating_sub(3) };
        if earlier > 0 { writeln!(out, "    {earlier} earlier turns  → itl show {invocation} --tools{suffix}")?; }
        for turn in &turns[earlier..] {
            let client = match turn.source {
                opencode::IMPORT => "OpenCode", pi::IMPORT => "Pi",
                s if s.contains("agy") => "agy", s if s.contains("claude") => "Claude", _ => "Codex",
            };
            let agent = if turn.subagent { " subagent" } else { "" };
            let source = match turn.basis {
                "client" => "client adapter", "stdout" => "observed stdout", "hooks" => "hooks", _ => "declared import",
            };
            let outcome = turn.outcome.unwrap_or("outcome unknown");
            write!(out, "    {client}{agent} turn ({source})  {outcome}  ·  tool entries {}", turn.calls.len())?;
            if turn.operation == Some("compact") { write!(out, "  ·  compaction")?; }
            if turn.skipped_foreign != 0 {
                write!(out, "  ·  other conversation tool updates skipped {}", turn.skipped_foreign)?;
            }
            if let Some(code) = turn.exit { write!(out, "  ·  child exit {code}")?; }
            if let Some(result) = turn.result { write!(out, "  → itl events inspect {result}{suffix}")?; }
            writeln!(out)?;
            if let Some(u) = &turn.usage {
                let show = |n: Option<u64>| n.map_or_else(|| "?".to_owned(), |n| n.to_string());
                writeln!(out, "      tokens  input {}  output {}  cache read {}  cache write {}  reasoning {}",
                         show(u.counts.input_tokens), show(u.counts.output_tokens), show(u.counts.cache_read_input_tokens),
                         show(u.counts.cache_creation_input_tokens), show(u.counts.reasoning_output_tokens))?;
            }
            if let Some(Interruption { stage, event: id }) = &turn.interruption {
                writeln!(out, "      observation stopped at {stage} · client identity unconfirmed  → itl events inspect {id}{suffix}")?;
                if turn.binding.is_none() && !turn.calls.is_empty() {
                    writeln!(out, "      tools observed on the process only, no confirmed conversation")?;
                }
            }
            let limit = if all { turn.calls.len() } else { 3 };
            for call in turn.calls.iter().take(limit) {
                let state = call.status.unwrap_or(if call.finish.is_none() { "no recorded finish" } else { "finished, result not reported" });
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

// The same turn projection as show, without labels, paths, client
// identifiers, raw payloads or a graph of downstream reactions.
#[derive(Serialize)]
struct Process<'a> {
    id: Id,
    outcome: Option<Outcome>,
    gap: bool,
    #[serde(flatten)]
    details: ToolDetails<'a>,
}

#[derive(Serialize)]
struct Report<'a> {
    schema: &'static str,
    head: Option<String>,
    session: Option<Id>,
    invocations: Vec<Process<'a>>,
}

fn with_report(store: &Store, history: crate::report::History, selected: Option<Id>,
               render: impl FnOnce(&Report) -> crate::Result<()>) -> crate::Result<()> {
    let head = history.map(|h| h.head().sha256.clone());
    let mut report = Report { schema: "itl-tools/v1", head, session: None, invocations: vec![] };
    let turns;
    if let Some(id) = selected {
        let view = store.view();
        let one = view.invocation(id);
        report.session = Some(one.map_or(id, |row| row.session));
        turns = Turns::read(store, |r| r.id == id || r.session == id)?;
        let process = |row: &Invocation| Process {
            id: row.id, outcome: row.outcome, gap: row.gap,
            details: turns.details(row.id),
        };
        if let Some(row) = one {
            report.invocations.push(process(row));
        } else {
            report.invocations.extend(view.invocations().filter(|r| r.session == id).map(process));
        }
    }
    render(&report)
}

pub fn tools(store: &Store, history: crate::report::History, selected: Option<Id>, out: &mut Vec<u8>) -> crate::Result<()> {
    with_report(store, history, selected, |report| {
        serde_json::to_writer(&mut *out, report)?;
        writeln!(out)?;
        Ok(())
    })
}

pub fn tool_summary(store: &Store, history: crate::report::History, selected: Id, suffix: &str,
                    out: &mut Vec<u8>) -> crate::Result<()> {
    with_report(store, history, Some(selected), |report| summary::print(report, selected, suffix, out))
}
