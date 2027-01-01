//! One immutable provider stream per invocation, observed or declared.
//! The commitment, bounds, matching and append rules are common to all formats.
use super::{agy, checkpoints, claude, codex, opencode, pi, records, Event, Events, Literal};
use crate::Result;
use itl_local::{Known, Lookup, APPLICATION, MAX_RECORDS};
use itl_standard::{Fact, Id, Outcome, Record};
use serde_json::{Map, Value};
use std::{collections::HashMap, io::{self, Read, Write}};

#[derive(PartialEq, Eq, Hash)]
pub(super) enum Handle {
    Codex(&'static str, String),
    Claude(String),
    Agy(&'static str, u64),
    Pi(String, String),
    Worker(u64),
}

// A parser rejects malformed rows with None. Other skips recognized
// non-tool activity and future event types without copying their payloads.
pub(super) enum Update {
    Other,
    Outcome(&'static str),
    // A Claude result ends tool pairing. The process may still resume.
    TurnEnd,
    Tool {
        name: &'static str,
        handle: Option<Handle>,
        opening: bool,
        status: Option<&'static str>,
        exit: Option<i64>,
    },
}

pub(super) fn status(value: Option<&Value>) -> Option<&'static str> {
    match value?.as_str()? {
        "completed" => Some("completed"),
        "failed" => Some("failed"),
        "cancelled" => Some("cancelled"),
        _ => None,
    }
}

fn event(source: &str, key: String, kind: &str, parent: Id) -> Event {
    Event {
        source: source.into(), key, kind: kind.into(), version: 1, occurred: None,
        inputs: vec![parent], data: Map::new(),
    }
}

pub(crate) const MAX_BYTES: usize = 32 * 1024 * 1024;
const LINE_BYTES: usize = 2 * 1024 * 1024;
const PI_AGENT_END_BYTES: usize = 8 * 1024 * 1024;
/// One event for each worker turn, named by the digest that the worker's own records give it.
const WORKER_TURN: &str = "worker-turn";
pub(super) const IMPORTS: [&str; 5] = [codex::IMPORT, agy::IMPORT, claude::IMPORT, opencode::IMPORT, pi::IMPORT];

pub(super) fn check(store: &impl Known, id: Id, source: &str) -> Result<()> {
    let key = id.to_string();
    for other in IMPORTS {
        if other != source && store.knows(super::identity(other, &key))? {
            return Err("another provider stream is already associated with this invocation".into());
        }
    }
    let step = store.invocation(id)?
        .ok_or("expected a recorded invocation in this worktree, see itl show")?;
    // EOF can arrive before the harness records the child's exit.
    if step.outcome == Some(Outcome::LaunchFailed) {
        return Err("the recorded process did not launch".into());
    }
    Ok(())
}

pub(crate) struct Observation {
    invocation: Id,
    source: &'static str,
    parsed: Result<Vec<Event>>,
}

impl Observation {
    pub(crate) fn stage(self, store: &impl Known, rows: &mut Vec<Record>) -> Option<String> {
        let Self { invocation, source, parsed } = self;
        let mut staged = Vec::new();
        let reason = if parsed.is_err() { "invalid or incomplete stream" } else { "could not record this edition" };
        let result = parsed.and_then(|events| {
            check(store, invocation, source)?;
            super::stage(store, invocation, None, &Events::of(events)?, &mut staged)?;
            Ok(())
        });
        let warning = if let Err(error) = result {
            // An invalid stream cannot disqualify a valid process observation
            // or file handoff. Leave the edition slot open for a declaration.
            let mut failure = event(source, format!("{invocation}/stdout"), "ToolCaptureFailed", invocation);
            failure.data.insert("reason".into(), reason.into());
            staged.clear();
            if let Err(e) = Events::of(vec![failure]).and_then(|failure| super::stage(store, invocation, None, &failure, &mut staged)) {
                return Some(format!("{error}, failure record unavailable ({e})"));
            }
            Some(error.to_string())
        } else { None };
        rows.append(&mut staged);
        warning
    }
}

pub(crate) enum Format { Codex, Claude, Agy, OpenCode, Pi, OpenCodeWorker, PiWorker }

impl Format {
    pub(crate) fn named(name: &str) -> Result<Self> {
        match name {
            "codex" => Ok(Self::Codex),
            "claude" => Ok(Self::Claude),
            "agy" => Ok(Self::Agy),
            "opencode" => Ok(Self::OpenCode),
            "pi" => Ok(Self::Pi),
            _ => Err("expected --tools codex, claude, agy, opencode or pi".into()),
        }
    }

    fn stream(self) -> (&'static str, &'static str, Stream) {
        match self {
            Self::Codex => ("Codex", codex::IMPORT, Stream::Codex(Default::default())),
            Self::Claude => ("Claude", claude::IMPORT, Stream::Claude(Default::default())),
            Self::Agy => ("agy", agy::IMPORT, Stream::Agy(Default::default())),
            Self::OpenCode => ("OpenCode", opencode::IMPORT, Stream::OpenCode(Default::default())),
            Self::Pi => ("Pi", pi::IMPORT, Stream::Pi(Default::default())),
            Self::OpenCodeWorker => ("OpenCode", opencode::IMPORT, Stream::Worker("opencode", Default::default())),
            Self::PiWorker => ("Pi", pi::IMPORT, Stream::Worker("pi", Default::default())),
        }
    }

    pub(crate) fn observe(self, invocation: Id, output: io::Result<Vec<u8>>) -> Observation {
        let (_, source, mut stream) = self.stream();
        let parsed = output.map_err(Into::into).and_then(|bytes| {
            let mut root = event(source, invocation.to_string(), "TurnObserved", invocation);
            root.data.insert("basis".into(), "stdout".into());
            // Reserve Finished, the optional output and its optional name.
            stream.parse(root, invocation, &bytes, MAX_RECORDS - 4)
        });
        Observation { invocation, source, parsed }
    }

    pub(super) fn import(self, invocation: Id) -> Result<()> {
        const MAX: u64 = MAX_BYTES as u64;
        let worker = matches!(self, Self::OpenCodeWorker | Self::PiWorker);
        let (name, source, mut stream) = self.stream();
        // Drain the producer before taking the writer lock. A pipe from itl run
        // may still need to record its start or completion in the same worktree.
        let mut input = io::stdin().lock();
        let mut bytes = Vec::new();
        input.by_ref().take(MAX + 1).read_to_end(&mut bytes)?;
        if bytes.len() as u64 > MAX {
            io::copy(&mut input, &mut io::sink())?;
            return Err(format!("{name} stream exceeds 32 MiB").into());
        }
        let mut root = event(source, invocation.to_string(), "TurnImported", invocation);
        root.data.insert("basis".into(), "declared".into());
        let mut events = stream.parse(root, invocation, &bytes, MAX_RECORDS - 2)?;
        drop(bytes);
        let id = events[0].id()?;
        let root = itl_adapters::git::root(&std::env::current_dir()?)?;
        let mut store = Lookup::writer(&root)?;
        check(&store, invocation, source)?;
        // An identical later declaration can verify an observed stream,
        // never extend it or change its basis.
        let observed = matches!(store.record(id)?.map(|r| r.fact),
            Some(Fact::Extension { topic: APPLICATION, cause, .. }) if cause == invocation);
        let again = |error: Box<dyn std::error::Error>| match worker && error.is::<super::OccurrenceConflict>() {
            true => "a turn of this worker is already recorded, here or for another invocation. \
                     Use a new invocation and transcript --stream --last-turn to add a later turn".into(),
            false => error,
        };
        let (added, rows) = if observed {
            events[0].kind = "TurnObserved".into();
            events[0].data.insert("basis".into(), "stdout".into());
            let added = super::stage(&store, invocation, None, &Events::of(events)?, &mut Vec::new())?;
            if !added.is_empty() { return Err("stdout recording differs from import".into()); }
            (added, vec![])
        } else { records(&root, &store, None, &Events::of(events)?).map_err(again)? };
        if !rows.is_empty() { store.prepare(rows)?; }
        store.confirm()?;
        let action = if added.is_empty() { "matched" } else { "declared" };
        writeln!(io::stdout().lock(), "{} new events  ·  {action} {name} turn {id}  → itl show {invocation}", added.len())?;
        Ok(())
    }
}

// Parse exactly as an import, but do not create or modify a declaration.
pub(super) fn worker_events(client: &str, invocation: Id, bytes: &[u8]) -> Result<Vec<Event>> {
    let format = match client {
        "opencode" => Format::OpenCodeWorker,
        "pi" => Format::PiWorker,
        _ => return Err("unsupported worker".into()),
    };
    let (_, source, mut stream) = format.stream();
    let mut root = event(source, invocation.to_string(), "TurnImported", invocation);
    root.data.insert("basis".into(), "declared".into());
    stream.parse(root, invocation, bytes, MAX_RECORDS - 2)
}

enum Stream {
    Claude(claude::Parser),
    Codex(codex::Parser),
    Agy(agy::Parser),
    OpenCode(opencode::Parser),
    Pi(pi::Parser),
    Worker(&'static str, checkpoints::Parser),
}

impl Stream {
    fn line(&self, raw: &[u8], source: &str, number: usize) -> Result<Value> {
        // Pi repeats the conversation at the end of each attempt. Check the
        // top-level type, independent of field order, before building a large tree.
        if raw.len() > LINE_BYTES {
            #[derive(serde::Deserialize)]
            struct Kind { r#type: String }
            if matches!(self, Self::Pi(_)) && raw.len() > PI_AGENT_END_BYTES {
                return Err(format!("Pi line {number} exceeds 8 MiB").into());
            }
            if !matches!(self, Self::Pi(_))
                || !matches!(serde_json::from_slice::<Kind>(raw), Ok(k) if k.r#type == "agent_end") {
                return Err(format!("provider line {number} exceeds 2 MiB").into());
            }
        }
        // Never include a parser diagnostic or a value from the input in an error.
        let Literal(row) = serde_json::from_slice(raw)
            .map_err(|_| format!("expected one {source} JSON stream, check line {number}"))?;
        Ok(row)
    }

    fn parse(&mut self, mut root: Event, invocation: Id, bytes: &[u8], limit: usize) -> Result<Vec<Event>> {
        let parent = root.id()?;
        let mut pending = HashMap::new();
        let mut updates = Vec::new();
        let mut rows = vec![];
        let mut lines = 0;
        let mut outcome = None;
        for raw in bytes.split_inclusive(|&b| b == b'\n') {
            lines += 1;
            let invalid = || format!("expected one {} JSON stream, check line {lines}", root.source);
            if outcome.is_some() { return Err(invalid().into()); }
            let row = self.line(raw, &root.source, lines)?;
            match self {
                Self::Codex(p) => updates.push((None, p.read(&row).ok_or_else(invalid)?)),
                Self::Agy(p) => updates.push((None, p.read(&row).ok_or_else(invalid)?)),
                Self::Claude(p) => p.read(&row, lines, &mut updates).ok_or_else(invalid)?,
                Self::OpenCode(p) => updates.push((None, p.read(&row).ok_or_else(invalid)?)),
                Self::Pi(p) => updates.push((None, p.read(&row, lines).ok_or_else(invalid)?)),
                Self::Worker(client, p) if lines == 1 => {
                    p.header(client, &row, &bytes[raw.len()..]).ok_or_else(invalid)?;
                }
                Self::Worker(_, p) => updates.push((None, p.read(&row, lines).ok_or_else(invalid)?)),
            }
            for (block, update) in updates.drain(..) {
                match update {
                    Update::Other => {}
                    Update::Outcome(state) => outcome = Some(state),
                    Update::TurnEnd => pending.clear(),
                    Update::Tool { mut name, handle, opening, status, exit } => {
                        if rows.len() >= limit {
                            return Err(format!("at most {limit} tool observations per stream").into());
                        }
                        let key = match block {
                            Some(i) => format!("{invocation}/{lines}/{i}"),
                            None => format!("{invocation}/{lines}"),
                        };
                        let mut obs = event(&root.source, key,
                                            if opening { "ToolStarted" } else { "ToolFinished" }, parent);
                        if let Some(i) = block { obs.data.insert("block".into(), i.into()); }
                        obs.data.insert("line".into(), lines.into());
                        if opening {
                            if let Some(key) = handle {
                                // Overlapping IDs are ambiguous for the rest of the turn.
                                pending.entry(key).and_modify(|v| *v = None).or_insert(Some((obs.id()?, name)));
                            }
                        } else {
                            if let Some(key) = handle {
                                if let Some(Some((start, operation))) = pending.get(&key) {
                                    obs.inputs.push(*start);
                                    name = *operation;
                                    pending.remove(&key);
                                }
                            }
                            if let Some(value) = status { obs.data.insert("status".into(), value.into()); }
                            if let Some(code) = exit { obs.data.insert("exit".into(), code.into()); }
                        }
                        obs.data.insert("tool".into(), name.into());
                        rows.push(obs);
                    }
                }
            }
        }
        match self {
            Self::Claude(p) => outcome = Some(p.finish(&mut root.data).ok_or("missing Claude system init")?),
            Self::Codex(p) if !p.started => return Err("missing Codex turn.started".into()),
            Self::Agy(p) if !p.confirmed => return Err("missing agy conversation ID from init or result".into()),
            Self::Agy(p) if p.skipped_foreign != 0 => {
                root.data.insert("skippedForeignSteps".into(), p.skipped_foreign.into());
            }
            Self::OpenCode(p) => {
                p.finish().ok_or("invalid OpenCode session or usage")?;
                root.data.insert("usage".into(), serde_json::to_value(&p.usage)?);
            }
            Self::Pi(p) => outcome = Some(p.finish(&mut root.data).ok_or("missing Pi agent_start or invalid usage")?),
            Self::Worker(_, p) => {
                outcome = Some(p.finish(&mut root.data).ok_or("incomplete worker stream")?);
                // Two exports can overlap. The journal admits one event
                // per key, so no turn can count for a second invocation.
                if rows.len() + p.turns_seen.len() > limit {
                    return Err(format!("at most {limit} tool observations and turns per stream").into());
                }
                rows.extend(p.turns_seen.drain(..).map(|turn| event(WORKER_TURN, turn, "WorkerTurnRecorded", parent)));
            }
            _ => {}
        }
        root.data.insert("sha256".into(), itl_engine::digest_hex(itl_engine::sha256(bytes)).into());
        root.data.insert("lines".into(), lines.into());
        root.data.insert("outcome".into(), outcome.unwrap_or("unknown").into());
        rows.insert(0, root);
        Ok(rows)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parse(format: Format, data: &str) -> Result<Vec<Event>> {
        let (_, source, mut parser) = format.stream();
        parser.parse(event(source, Id(1).to_string(), "TurnImported", Id(1)), Id(1), data.as_bytes(), 16)
    }

    #[test]
    fn worker_stream_is_bounded_by_its_digest_client_and_turns() {
        let usage = serde_json::to_value(super::super::usage::Usage::default()).unwrap();
        let body = [
            serde_json::json!({"type":"turn_start","operation":"prompt","turn":"a".repeat(64),"usage":usage}),
            serde_json::json!({"type":"tool_start","call":1}),
            serde_json::json!({"type":"tool_end","call":1,"status":"completed"}),
            serde_json::json!({"type":"turn_end","phase":"settled"}),
            serde_json::json!({"type":"turn_start","operation":"prompt","turn":"b".repeat(64),"usage":usage}),
            serde_json::json!({"type":"tool_start","call":1}),
            serde_json::json!({"type":"tool_end","call":1,"status":"failed","exit":7}),
            serde_json::json!({"type":"turn_end","phase":"failed"}),
        ].map(|v| v.to_string()).join("\n");
        let wrap = |body: &str| {
            let sha = itl_engine::digest_hex(itl_engine::sha256(body.as_bytes()));
            let header = serde_json::json!({"type":"itl-offline-stream","client":"pi","version":1,
                "turns":2,"checkpoint":"1".repeat(64),"sha256":sha});
            format!("{header}\n{body}")
        };
        let stream = wrap(&body);
        let events = parse(Format::PiWorker, &stream).unwrap();
        assert_eq!(events.len(), 7);
        let turns: Vec<_> = events[5..].iter().map(|e| (e.source.as_str(), e.key.clone(), e.inputs.clone())).collect();
        let root = events[0].id().unwrap();
        assert_eq!(turns, [(WORKER_TURN, "a".repeat(64), vec![root]), (WORKER_TURN, "b".repeat(64), vec![root])]);
        for turn in ["a".repeat(64), "private".into()] {
            assert!(parse(Format::PiWorker, &wrap(&body.replace(&"b".repeat(64), &turn))).is_err());
        }
        assert_eq!(events[4].inputs[1], events[3].id().unwrap());
        assert_eq!(events[4].data["exit"], 7);
        assert_eq!(events[0].data["turns"][1]["outcome"], "failed");
        for phase in ["cancelled", "failed", "running"] {
            let stopped = body.lines().filter(|line| !line.contains("completed"))
                .collect::<Vec<_>>().join("\n").replace("settled", phase);
            let resumed = parse(Format::PiWorker, &wrap(&stopped));
            if phase == "running" {
                assert!(resumed.is_err());
            } else {
                let rows = resumed.unwrap();
                assert_eq!(rows[0].data["turns"][0]["outcome"], phase);
                assert_eq!(rows[3].inputs[1], rows[2].id().unwrap());
            }
        }
        assert!(parse(Format::OpenCodeWorker, &stream).is_err());
        assert!(parse(Format::Pi, &stream).is_err());
        assert!(parse(Format::PiWorker, &stream.replace("failed", "completed")).is_err());
        assert!(parse(Format::PiWorker, &wrap(&body.replace("tool_end", "tool_start"))).is_err());
        assert!(parse(Format::PiWorker, &wrap(body.rsplit_once('\n').unwrap().0)).is_err());
    }

    #[test]
    fn opencode_preserves_only_settled_tool_metadata_and_counts_reasoning_once() {
        let steps = r#"{"type":"step_start","sessionID":"private-session","part":{"type":"step-start","messageID":"a","sessionID":"private-session"}}
{"type":"tool_use","sessionID":"private-session","part":{"type":"tool","messageID":"a","sessionID":"private-session","id":"private-tool","tool":"shell","state":{"status":"completed","input":{"command":"private-command"},"metadata":{"metadata":{"status":"completed","exit":9}},"output":"private-output"}}}
{"type":"step_finish","sessionID":"private-session","part":{"type":"step-finish","sessionID":"private-session","messageID":"a","tokens":{"input":11,"output":8,"reasoning":3,"cache":{"read":7,"write":1}},"cost":0}}
"#;
        let failure = r#"{"type":"error","sessionID":"private-session","error":{"type":"provider.auth","message":"private-text"}}"#;
        let partial = parse(Format::OpenCode, steps).unwrap();
        assert_eq!(partial[0].data["outcome"], "unknown");
        assert_eq!(partial[0].data["usage"]["output_tokens"], 11);
        assert_eq!(partial[0].data["usage"]["reasoning_output_tokens"], 3);
        assert!(partial[0].data["usage"]["provider_cost_usd"].is_null());
        assert_eq!(partial.len(), 2);
        assert_eq!(partial[1].kind, "ToolFinished");
        assert_eq!(partial[1].inputs.len(), 1);
        assert_eq!(partial[1].data["exit"], 9);
        assert_eq!(partial[1].data["status"], "failed");
        let failed = parse(Format::OpenCode, &format!("{steps}{failure}")).unwrap();
        assert_eq!(failed[0].data["outcome"], "failed");
        assert!(!serde_json::to_string(&failed).unwrap().contains("private-"));
        for invalid in [steps.replacen("private-session", "another", 1), format!("{steps}{steps}"),
                        steps.replace("completed", "running"), format!("{steps}{{\"private-truncated\"")] {
            let error = parse(Format::OpenCode, &invalid).err().unwrap();
            assert!(!error.to_string().contains("private-"));
        }
    }

    #[test]
    fn pi_preparation_belongs_to_the_next_prompt_and_repeated_messages_stay_bounded() {
        let header = r#"{"type":"session","version":3,"id":"private-id"}"#;
        let prep = r#"{"type":"compaction_start","reason":"threshold"}
{"type":"compaction_end","result":{"usage":{"input":9,"output":1}}}
{"type":"entry_appended","entry":{"type":"usage","usage":{"input":4,"output":1}}}"#;
        let run = r#"{"type":"agent_start"}
{"type":"message_end","message":{"role":"assistant","stopReason":"stop","usage":{"input":10,"output":1}}}
{"type":"agent_end","willRetry":false}
{"type":"agent_settled","aborted":false}"#;
        let rows = parse(Format::Pi, &format!("{header}\n{prep}\n{run}\n{prep}\n{prep}\n{run}")).unwrap();
        let parts = &rows[0].data["turns"];
        assert_eq!(parts[0]["usage"]["input_tokens"], 23);
        assert_eq!(parts[1]["usage"]["input_tokens"], 36);
        // The newline is part of the bound. A nested type or a second
        // type field must never grant a larger allowance.
        let (_, source, pi) = Format::Pi.stream();
        let padded = |row: &str, size: usize| row.replace('@', &"x".repeat(size - row.len())) + "\n";
        let end = r#"{"messages":[{"content":"@"}],"type":"agent_end"}"#;
        let cap = 8 * 1024 * 1024;
        for size in [cap - 1, cap, cap + 1] {
            let line = padded(end, size);
            assert_eq!(line.len(), size);
            assert_eq!(pi.line(line.as_bytes(), source, 3).is_ok(), size <= cap);
        }
        let other = r#"{"type":"message_update","extra":{"type":"agent_end","text":"@"}}"#;
        let ordinary = 2 * 1024 * 1024;
        assert!(pi.line(padded(other, ordinary).as_bytes(), source, 2).is_ok());
        for row in [other, r#"{"type":"agent_end","type":"message_update","text":"@"}"#] {
            assert!(pi.line(padded(row, ordinary + 1).as_bytes(), source, 2).is_err());
        }
        let long = padded(end, ordinary + 1);
        for format in [Format::OpenCode, Format::Agy, Format::Codex, Format::Claude,
                       Format::PiWorker, Format::OpenCodeWorker] {
            let (_, source, stream) = format.stream();
            assert!(stream.line(long.as_bytes(), source, 1).is_err());
        }
    }

    #[test]
    fn pi_uses_final_messages_once_across_retry_and_compaction() {
        let rows = r#"{"type":"session","version":3,"id":"private-session"}
{"type":"agent_start"}
{"type":"turn_start"}
{"type":"message_end","message":{"role":"user","content":"private-instruction"}}
{"type":"message_end","message":{"role":"assistant","stopReason":"error","errorMessage":"private-error","usage":{"input":0,"output":0,"totalTokens":0}}}
{"type":"agent_end","willRetry":true}
{"type":"auto_retry_start","errorMessage":"private-error"}
{"type":"compaction_end","result":{"summary":"private-summary","usage":{"input":2,"output":1,"cacheRead":0,"cacheWrite":0}}}
{"type":"agent_start"}
{"type":"turn_start"}
{"type":"message_update","usage":{"input":99999}}
{"type":"message_end","message":{"role":"assistant","stopReason":"stop","usage":{"input":7,"output":3,"reasoning":1,"cacheRead":4,"cacheWrite":0}}}
{"type":"turn_end","message":{"role":"assistant","usage":{"input":7}}}
{"type":"agent_end","messages":[{"role":"assistant","usage":{"input":7}}],"willRetry":false}
"#;
        let finished = format!("{rows}{{\"type\":\"agent_settled\",\"aborted\":false}}\n");
        let events = parse(Format::Pi, &finished).unwrap();
        assert_eq!(events[0].data["outcome"], "completed");
        let u = &events[0].data["usage"];
        assert_eq!(u["steps"], 3);
        assert_eq!(u["steps_without_usage"], 1);
        assert!(u["input_tokens"].is_null());
        assert_eq!(u["known_usage"]["input_tokens"], 9);
        assert_eq!(u["known_usage"]["output_tokens"], 4);
        assert_eq!(u["known_usage"]["reasoning_output_tokens"], 1);
        assert!(!serde_json::to_string(&events).unwrap().contains("private-"));
        assert_eq!(parse(Format::Pi, rows).unwrap()[0].data["outcome"], "unknown");
        let next = r#"{"type":"agent_start"}
{"type":"turn_start"}
{"type":"message_end","message":{"role":"assistant","stopReason":"stop","usage":{"input":99,"output":1}}}
{"type":"turn_end"}
{"type":"message_start","message":{"role":"assistant"}}
{"type":"message_end","message":{"role":"assistant","stopReason":"error","usage":{"input":10,"output":1}}}
{"type":"agent_end","willRetry":false}
{"type":"agent_settled","aborted":false}
"#;
        let multi = parse(Format::Pi, &format!("{finished}{next}")).unwrap();
        let parts = &multi[0].data["turns"];
        assert_eq!(parts[0]["outcome"], "completed");
        assert_eq!(parts[1]["outcome"], "failed");
        assert_eq!(parts[1]["usage"]["input_tokens"], 109);
        assert_eq!(parts[1]["usage"]["steps"], 2);
        for (from, to, outcome) in [("\"stop\"", "\"error\"", "failed"), ("\"aborted\":false", "\"aborted\":true", "cancelled")] {
            assert_eq!(parse(Format::Pi, &finished.replace(from, to)).unwrap()[0].data["outcome"], outcome);
        }
        for extra in [r#"{"type":"response","command":"prompt"}"#, r#"{"type":"message","parentId":null}"#,
                      r#"{"type":"session","version":3,"id":"private-session"}"#,
                      r#"{"type":"agent_start","sessionId":"different"}"#,
                      "{\"type\":\"agent_start\"}\n{\"type\":\"message_end\",\"message\":{\"role\":\"user\"}}",
                      "{\"type\":\"agent_start\",\"type\":\"private-duplicate\"}", "{\"type\":\"agent_start\""] {
            assert!(parse(Format::Pi, &format!("{rows}{extra}")).is_err());
        }
    }
}
