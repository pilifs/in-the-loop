//! A user can declare one immutable provider stream for a recorded invocation.
//! The commitment, bounds, matching and append rules are common to all formats.
use super::{agy, claude, codex, commit, Event, Literal};
use crate::Result;
use itl_standard::Id;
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

pub(super) const IMPORTS: [&str; 3] = [codex::IMPORT, agy::IMPORT, claude::IMPORT];

pub(super) enum Stream {
    Claude(claude::Parser),
    Codex(codex::Parser),
    Agy(agy::Parser),
}

impl Stream {
    fn parse(&mut self, mut root: Event, invocation: Id, bytes: &[u8]) -> Result<Vec<Event>> {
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
            let invalid = || format!("expected one {} JSON turn, check line {lines}", root.source);
            if outcome.is_some() { return Err(invalid().into()); }
            let Literal(row) = serde_json::from_slice(raw).map_err(|_| invalid())?;
            match self {
                Self::Codex(p) => updates.push((None, p.read(&row).ok_or_else(invalid)?)),
                Self::Agy(p) => updates.push((None, p.read(&row).ok_or_else(invalid)?)),
                Self::Claude(p) => p.read(&row, &mut updates).ok_or_else(invalid)?,
            }
            for (block, update) in updates.drain(..) {
                match update {
                    Update::Other => {}
                    Update::Outcome(state) => outcome = Some(state),
                    Update::Tool { mut name, handle, opening, status, exit } => {
                        if rows.len() >= itl_local::MAX_RECORDS - 2 {
                            return Err("at most 4094 tool observations per turn".into());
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
            Self::Claude(p) if !p.started => return Err("missing Claude system init".into()),
            Self::Codex(p) if !p.started => return Err("missing Codex turn.started".into()),
            Self::Agy(p) if !p.started => return Err("missing agy init".into()),
            _ => {}
        }
        root.data.insert("basis".into(), "declared".into());
        root.data.insert("sha256".into(), itl_engine::digest_hex(itl_engine::sha256(bytes)).into());
        root.data.insert("lines".into(), lines.into());
        root.data.insert("outcome".into(), outcome.unwrap_or("unknown").into());
        rows.insert(0, root);
        Ok(rows)
    }

    pub(super) fn import(mut self, invocation: Id) -> Result<()> {
        const MAX: u64 = 32 * 1024 * 1024;
        let (name, source) = match self {
            Self::Codex(_) => ("Codex", codex::IMPORT),
            Self::Agy(_) => ("agy", agy::IMPORT),
            Self::Claude(_) => ("Claude", claude::IMPORT),
        };
        // Drain the producer before taking the writer lock. A pipe from itl run
        // may still need to record its start or completion in the same worktree.
        let mut input = io::stdin().lock();
        let mut bytes = Vec::new();
        input.by_ref().take(MAX + 1).read_to_end(&mut bytes)?;
        if bytes.len() as u64 > MAX {
            io::copy(&mut input, &mut io::sink())?;
            return Err(format!("{name} stream exceeds 32 MiB").into());
        }
        let root = event(source, invocation.to_string(), "TurnImported", invocation);
        let rows = self.parse(root, invocation, &bytes)?;
        drop(bytes);
        let id = rows[0].id()?;
        let root = itl_adapters::git::root(&std::env::current_dir()?)?;
        let added = commit(&root, rows, Some((invocation, source)))?;
        writeln!(io::stdout().lock(), "{} new events  ·  declared {name} turn {id}  → itl events --from {id}", added.len())?;
        Ok(())
    }
}
