//! One immutable provider stream per invocation, observed or declared.
//! The commitment, bounds, matching and append rules are common to all formats.
use super::{agy, claude, codex, records, Event, Events, Literal};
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
pub(super) const IMPORTS: [&str; 3] = [codex::IMPORT, agy::IMPORT, claude::IMPORT];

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

pub(crate) enum Format { Codex, Claude, Agy }

impl Format {
    pub(crate) fn named(name: &str) -> Result<Self> {
        match name {
            "codex" => Ok(Self::Codex),
            "claude" => Ok(Self::Claude),
            "agy" => Ok(Self::Agy),
            _ => Err("expected --tools codex, claude or agy".into()),
        }
    }

    fn stream(self) -> (&'static str, &'static str, Stream) {
        match self {
            Self::Codex => ("Codex", codex::IMPORT, Stream::Codex(Default::default())),
            Self::Claude => ("Claude", claude::IMPORT, Stream::Claude(Default::default())),
            Self::Agy => ("agy", agy::IMPORT, Stream::Agy(Default::default())),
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
        let (added, rows) = if observed {
            events[0].kind = "TurnObserved".into();
            events[0].data.insert("basis".into(), "stdout".into());
            let added = super::stage(&store, invocation, None, &Events::of(events)?, &mut Vec::new())?;
            if !added.is_empty() { return Err("stdout recording differs from import".into()); }
            (added, vec![])
        } else { records(&root, &store, None, &Events::of(events)?)? };
        if !rows.is_empty() { store.prepare(rows)?; }
        store.confirm()?;
        let action = if added.is_empty() { "matched" } else { "declared" };
        writeln!(io::stdout().lock(), "{} new events  ·  {action} {name} turn {id}  → itl show {invocation}", added.len())?;
        Ok(())
    }
}

enum Stream {
    Claude(claude::Parser),
    Codex(codex::Parser),
    Agy(agy::Parser),
}

impl Stream {
    fn parse(&mut self, mut root: Event, invocation: Id, bytes: &[u8], limit: usize) -> Result<Vec<Event>> {
        let parent = root.id()?;
        let mut pending = HashMap::new();
        let mut updates = Vec::new();
        let mut rows = vec![];
        let mut lines = 0;
        let mut outcome = None;
        for raw in bytes.split_inclusive(|&b| b == b'\n') {
            lines += 1;
            if raw.len() > 2 * 1024 * 1024 {
                return Err(format!("provider line {lines} exceeds 2 MiB").into());
            }
            // Never include a parser diagnostic or a value from the input in an error.
            let invalid = || format!("expected one {} JSON stream, check line {lines}", root.source);
            if outcome.is_some() { return Err(invalid().into()); }
            let Literal(row) = serde_json::from_slice(raw).map_err(|_| invalid())?;
            match self {
                Self::Codex(p) => updates.push((None, p.read(&row).ok_or_else(invalid)?)),
                Self::Agy(p) => updates.push((None, p.read(&row).ok_or_else(invalid)?)),
                Self::Claude(p) => p.read(&row, lines, &mut updates).ok_or_else(invalid)?,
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
            _ => {}
        }
        root.data.insert("sha256".into(), itl_engine::digest_hex(itl_engine::sha256(bytes)).into());
        root.data.insert("lines".into(), lines.into());
        root.data.insert("outcome".into(), outcome.unwrap_or("unknown").into());
        rows.insert(0, root);
        Ok(rows)
    }
}
