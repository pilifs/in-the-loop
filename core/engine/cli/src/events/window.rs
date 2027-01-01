//! Recorded work in one journal, cut at the exact starts of the commit calls.
use super::{entries, hooks, origin, Event};
use crate::{provenance::links, Result};
use itl_adapters::git;
use itl_local::{agents::checkout, Lookup, Store, APPLICATION, MAX_RECORDS};
use itl_standard::Id;
use serde::{Deserialize, Serialize};
use std::{collections::HashSet, path::Path};

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
pub(crate) struct Boundary {
    pub journal: String,
    pub head: String,
    pub offset: u64,
    pub session: Id,
    pub launch: Id,
    pub call: Id,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub agent: Option<Id>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub turn: Option<Id>,
    pub client: String,
}

impl Boundary {
    pub fn same_stream(&self, other: &Self) -> bool {
        self.journal == other.journal && self.client == other.client && self.session == other.session && self.agent == other.agent
    }

    pub fn same_launch(&self, other: &Self) -> bool { self.same_stream(other) && self.launch == other.launch }

    fn check(&self, store: &Lookup) -> Result<()> {
        let start = origin::start(store, &self.client, self.session, self.call)?.ok_or("missing tool start")?;
        if start.launch != self.launch || start.offset != self.offset || start.head != self.head
            || start.turn != self.turn || start.agent != self.agent {
            return Err("tool start differs from the recorded boundary".into());
        }
        Ok(())
    }
}

/// A receipt never supplies a path. Prefer a registered stream, even for a
/// retired checkout. Older clients only left the worktree registration.
fn source(root: &Path, journal: &str) -> Result<Lookup> {
    if let Ok(Some(store)) = Lookup::registered(root, journal) { return Ok(store); }
    let matches = |at: &Path| {
        at.join(".git").symlink_metadata().is_ok_and(|m| m.is_file() || m.is_dir())
            && Store::location(at).is_ok_and(|dir| dir.file_name().and_then(|s| s.to_str()) == Some(journal))
    };
    let (here, common) = checkout(root)?;
    let producer = if matches(&here) { here } else {
        let mut found = git::worktrees(&here)?.into_iter().filter(|at| {
            matches(at) && checkout(at).is_ok_and(|(actual, git)| actual == *at && git == common)
        });
        let only = found.next().ok_or("producer checkout unavailable")?;
        if found.next().is_some() { return Err("ambiguous producer checkout".into()); }
        only
    };
    Lookup::inspect(&producer, journal)?.ok_or_else(|| "no local history".into())
}

pub(crate) fn verified(root: &Path, marker: &Boundary) -> bool {
    source(root, &marker.journal).and_then(|store| marker.check(&store)).is_ok()
}

#[derive(Serialize)]
pub(crate) struct Call {
    id: Id,
    turn: Id,
    launch: Id,
    offset: u64,
}

#[derive(Default)]
pub(crate) struct Interval {
    pub turns: Vec<Id>,
    pub calls: Vec<Call>,
}

/// Count a turn on a prompt or a new call. A late result for earlier work
/// does not carry that work forward. One call can make two commits.
pub(crate) fn turns(root: &Path, through: &Boundary, after: Option<&Boundary>) -> Result<Interval> {
    let store = source(root, &through.journal)?;
    through.check(&store)?;
    let turn = through.turn.ok_or("no turn for this call")?;
    let first = match after {
        Some(last) if last == through => return Ok(Interval { turns: vec![turn], calls: vec![
            Call { id: through.call, turn, launch: through.launch, offset: through.offset },
        ] }),
        Some(last) if last.same_launch(through) => {
            last.check(&store)?;
            last.call
        }
        Some(_) => return Err("boundaries from different launches".into()),
        None => through.launch,
    };
    collect(root, &store, through, first, None)
}

// SessionStarted and its invocation are filed together. Check the mode in
// that group, so even a distant, unrelated fork can show its own first turns.
fn resumed(store: &Lookup, through: &Boundary) -> Result<bool> {
    let before = store.before_group(through.launch)?;
    let group = store.groups(before.as_ref())?.next().ok_or("missing launch group")??;
    let mut read = entries(store);
    for row in group.attachments {
        if row.topic != APPLICATION || row.cause != through.session || row.offset >= through.offset { continue; }
        let event = read(row.id, row.sha256)?.event;
        if event.inputs != [through.launch] { continue; }
        if event.version != 1 || event.kind != "SessionStarted" || event.data.contains_key("agent")
            || !hooks::client(&event.source).is_some_and(|client| client.name == through.client) { break; }
        return match event.data.get("mode").and_then(|s| s.as_str()) {
            Some("resume") => Ok(true),
            Some("startup" | "fork" | "clear") => Ok(false),
            _ => Err("unknown launch mode".into()),
        };
    }
    Err("missing session start".into())
}

/// Only a verified continuation can supply an earlier boundary. None is
/// positive evidence for an independent start, not a missing resume marker.
pub(crate) fn continuation(root: &Path, through: &Boundary, previous: &Boundary, incomplete: bool) -> Result<Option<Interval>> {
    if !previous.same_stream(through) || previous.launch == through.launch {
        return Err("expected another launch in the same stream".into());
    }
    let store = source(root, &through.journal)?;
    through.check(&store)?;
    if !resumed(&store, through)? { return Ok(None); }
    // A gap in an earlier launch can break a resume but cannot affect a fresh start.
    if incomplete { return Err("incomplete launch in continuation".into()); }
    // Resuming a conversation says nothing about its subagents resuming.
    if through.agent.is_some() || through.turn.is_none() || previous.turn.is_none() {
        return Err("unconfirmed producer across launches".into());
    }
    previous.check(&store)?;
    let chain = Resume { active: previous.launch, closed: false };
    Ok(Some(collect(root, &store, through, previous.call, Some(chain))?))
}

/// The session can have several launches, even within the same batch.
/// Hook order establishes whether each launch ended before the next one.
struct Resume { active: Id, closed: bool }

impl Resume {
    fn advance(&mut self, event: &Event) -> Result<()> {
        // Results alone can arrive late and refer to an older launch.
        if event.kind == "ToolFinished" { return Ok(()); }
        let [launch] = event.inputs.as_slice() else { return Err("unknown hook owner".into()) };
        if event.kind == "SessionStarted" {
            if !self.closed || *launch == self.active || event.data.contains_key("agent")
                || event.data.get("mode").and_then(|s| s.as_str()) != Some("resume") {
                return Err("unconfirmed session continuation".into());
            }
            self.active = *launch;
            self.closed = false;
        } else if self.closed || self.active != *launch || event.kind == "EventLost" {
            return Err("interrupted session history".into());
        } else if event.kind == "SessionEnded" {
            if event.data.contains_key("agent") || event.data.get("reason").and_then(|s| s.as_str()) == Some("clear") {
                return Err("session reset or unrelated end".into());
            }
            self.closed = true;
        }
        Ok(())
    }
}

// A busy worktree can add thousands of unrelated facts between two
// calls. Keep the same limit on session work even across a long gap.
fn references(root: &Path, store: &Lookup, through: &Boundary, first: Id) -> Result<Vec<links::Reference>> {
    let (lower, _) = store.position(first)?.ok_or("unknown start of interval")?;
    if lower >= through.offset { return Err("unordered turn interval".into()); }
    if through.offset - lower > MAX_RECORDS as u64 {
        return links::session(root, store, &through.journal, through.session, lower, through.offset);
    }
    let before = store.before_group(first)?;
    let mut rows = Vec::new();
    for group in store.groups(before.as_ref())?.take(MAX_RECORDS + 1) {
        let group = group?;
        rows.extend(group.attachments.into_iter().filter(|row| row.offset > lower && row.offset <= through.offset
            && row.topic == APPLICATION && row.cause == through.session).map(|row| (row.offset, row.id, row.sha256)));
        if group.head.next > through.offset { break; }
    }
    Ok(rows)
}

fn collect(root: &Path, store: &Lookup, through: &Boundary, first: Id, mut resume: Option<Resume>) -> Result<Interval> {
    let mut read = entries(store);
    let mut seen = HashSet::new();
    let mut interval = Interval::default();
    for (offset, call, digest) in references(root, store, through, first)? {
        let event = read(call, digest)?.event;
        if event.version != 1 || !hooks::client(&event.source).is_some_and(|client| client.name == through.client) {
            return Err("unknown session event".into());
        }
        if let Some(chain) = &mut resume {
            chain.advance(&event)?;
        } else if event.inputs != [through.launch] { continue; }
        if !matches!(event.kind.as_str(), "PromptSubmitted" | "ToolStarted")
            || origin::handle(&event, "agent")? != through.agent { continue; }
        let turn = origin::handle(&event, "turn")?.ok_or("unnamed turn in interval")?;
        if seen.insert(turn) { interval.turns.push(turn); }
        if event.kind == "ToolStarted" {
            interval.calls.push(Call { id: call, turn, launch: event.inputs[0], offset });
        }
        // through.check verified the exact group head at this offset on
        // this open journal before either lookup path began.
        if call == through.call && offset == through.offset { return Ok(interval); }
    }
    Err("turn interval did not reach the commit call".into())
}
