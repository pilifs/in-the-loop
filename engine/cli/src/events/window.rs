//! Recorded work in one launch, cut at the exact starts of the commit calls.
use super::{entries, hooks, origin};
use crate::Result;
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
    pub fn same_launch(&self, other: &Self) -> bool {
        self.journal == other.journal && self.client == other.client && self.session == other.session
            && self.launch == other.launch && self.agent == other.agent
    }

    fn check(&self, store: &Lookup) -> Result<()> {
        let start = origin::start(store, &self.client, self.session, self.call)?.ok_or("missing tool start")?;
        if start.launch != self.launch || start.offset != self.offset || start.head != self.head
            || start.turn != self.turn || start.agent != self.agent {
            return Err("tool start differs from the recorded boundary".into());
        }
        Ok(())
    }
}

/// A receipt never supplies a path. Only a checkout still registered with
/// this repository can supply a journal, and its stream must match exactly.
fn source(root: &Path, journal: &str) -> Result<Lookup> {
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

/// Count a turn on a prompt or a new call. A late result for earlier work
/// does not carry that work forward. One call can make two commits.
pub(crate) fn turns(root: &Path, through: &Boundary, after: Option<&Boundary>) -> Result<Vec<Id>> {
    let store = source(root, &through.journal)?;
    through.check(&store)?;
    let turn = through.turn.ok_or("no turn for this call")?;
    let first = match after {
        Some(last) if last == through => return Ok(vec![turn]),
        Some(last) if last.same_launch(through) => {
            last.check(&store)?;
            last.call
        }
        Some(_) => return Err("boundaries from different launches".into()),
        None => through.launch,
    };
    let (lower, _) = store.position(first)?.ok_or("unknown start of interval")?;
    if lower >= through.offset || through.offset - lower > MAX_RECORDS as u64 {
        return Err("unordered or oversized turn interval".into());
    }
    let before = store.before_group(first)?;
    let mut read = entries(&store);
    let mut seen = HashSet::new();
    let mut turns = Vec::new();
    for group in store.groups(before.as_ref())?.take(MAX_RECORDS + 1) {
        let group = group?;
        for row in group.attachments {
            if row.offset <= lower || row.offset > through.offset || row.topic != APPLICATION || row.cause != through.session {
                continue;
            }
            let event = read(row.id, row.sha256)?.event;
            if event.version != 1 || event.inputs != [through.launch]
                || !matches!(event.kind.as_str(), "PromptSubmitted" | "ToolStarted")
                || !hooks::client(&event.source).is_some_and(|client| client.name == through.client)
                || origin::handle(&event, "agent")? != through.agent { continue; }
            let id = origin::handle(&event, "turn")?.ok_or("unnamed turn in interval")?;
            if seen.insert(id) { turns.push(id); }
            if row.id == through.call && row.offset == through.offset && group.head.sha256 == through.head {
                return Ok(turns);
            }
        }
        if group.head.next > through.offset { break; }
    }
    Err("turn interval did not reach the commit call".into())
}
