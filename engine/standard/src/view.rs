//! One derived index per repository. No clocks or I/O during replay.
use crate::{Agent, Fact, Id, Oid, Outcome, Record, Source};
use itl_engine::{At, Rule};
use std::collections::{hash_map::Entry, BTreeMap, HashMap};

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Invocation {
    pub id: Id,
    pub session: Id,
    pub at_ms: u64,
    pub base: Option<Oid>,
    pub instructions: Option<[u8; 32]>,
    pub outcome: Option<Outcome>,
    pub gap: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Claim {
    pub id: Id,
    pub session: Id,
    pub commit: Oid,
    pub source: Source,
    pub withdrawn_by: Option<Id>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Decision { Applied, Duplicate, Conflict, MissingCause, Invalid, Opaque }

/// Every first delivery, and whether it was applied: only an applied record can cause an extension.
/// The table holds a record's position and not the record. A record is 144 bytes and a position
/// with its ID is 32, so the table is a fifth of the size to probe and to move when it grows, and
/// the records sit in arrival order in a list that grows in place.
#[derive(Clone, Debug, Default)]
struct Seen {
    rows: Vec<Record>,
    applied: Vec<bool>,
    at: HashMap<Id, usize>,
}

impl Seen {
    fn position(&self, id: Id) -> Option<usize> { self.at.get(&id).copied() }
}

/// As for the table of records this replaces: the same deliveries, in whatever order they arrived.
impl PartialEq for Seen {
    fn eq(&self, other: &Self) -> bool {
        self.rows.len() == other.rows.len() && self.rows.iter().zip(&self.applied).all(|(row, applied)| {
            other.position(row.id).is_some_and(|i| other.rows[i] == *row && other.applied[i] == *applied)
        })
    }
}

impl Eq for Seen {}

/// First delivery wins. Conflicting and incomplete evidence stays visible.
/// All maps are private so callers can only change a view by replaying events.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct View {
    seen: Seen,
    commits: BTreeMap<Oid, Vec<Oid>>,
    sessions: BTreeMap<Id, Agent>,
    agents: BTreeMap<Id, Agent>,
    starts: Vec<Id>,
    invocations: HashMap<Id, Invocation>,
    claims: BTreeMap<Id, Claim>,
    issues: Vec<(u64, Id, Decision)>,
}

impl View {
    pub fn session(&self, id: Id) -> Option<Agent> { self.sessions.get(&id).copied() }
    pub fn parents(&self, id: &Oid) -> Option<&[Oid]> { self.commits.get(id).map(Vec::as_slice) }
    /// Only applied starts are invocations. A rejected record can still be in `seen`.
    pub fn invocation(&self, id: Id) -> Option<&Invocation> { self.invocations.get(&id) }
    pub fn invocations(&self) -> impl DoubleEndedIterator<Item = &Invocation> {
        self.starts.iter().map(|id| &self.invocations[id])
    }
    pub fn claims(&self) -> impl Iterator<Item = &Claim> { self.claims.values() }
    pub fn contributors<'a>(&'a self, commit: &'a Oid) -> impl Iterator<Item = &'a Claim> {
        self.claims().filter(move |c| &c.commit == commit && c.withdrawn_by.is_none())
    }
    pub fn issues(&self) -> &[(u64, Id, Decision)] { &self.issues }
    pub fn record(&self, id: Id) -> Option<&Record> { self.seen.position(id).map(|i| &self.seen.rows[i]) }

    fn apply(&mut self, row: &Record) -> Decision {
        use Decision::*;
        let id = row.id;
        // One probe both finds an earlier delivery and keeps this one.
        let position = self.seen.rows.len();
        match self.seen.at.entry(id) {
            Entry::Occupied(first) => return if self.seen.rows[*first.get()] == *row { Duplicate } else { Conflict },
            Entry::Vacant(slot) => { slot.insert(position); }
        }
        self.seen.rows.push(row.clone());
        self.seen.applied.push(false);
        if !row.valid() { return Invalid; }
        match &row.fact {
            Fact::Observed { commit, parents } => {
                if let Some(previous) = self.commits.get(commit) {
                    if parents != previous { return Conflict; }
                }
                self.commits.insert(commit.clone(), parents.clone());
            }
            Fact::Session { agent } => {
                if self.agents.get(&agent.id).is_some_and(|known| known != agent) {
                    return Conflict;
                }
                self.agents.insert(agent.id, *agent);
                self.sessions.insert(id, *agent);
            }
            Fact::Started { session, at_ms, base, instructions } => {
                if !self.sessions.contains_key(session)
                    || base.as_ref().is_some_and(|oid| !self.commits.contains_key(oid))
                {
                    return MissingCause;
                }
                self.starts.push(id);
                self.invocations.insert(id, Invocation {
                    id, session: *session, at_ms: *at_ms, base: base.clone(),
                    instructions: *instructions, outcome: None, gap: false,
                });
            }
            Fact::Finished { invocation, outcome } => {
                let Some(start) = self.invocations.get_mut(invocation) else { return MissingCause };
                if let Some(first) = start.outcome {
                    return if first == *outcome { Duplicate } else { Conflict };
                }
                start.outcome = Some(*outcome);
            }
            Fact::Gap { invocation } => {
                let Some(start) = self.invocations.get_mut(invocation) else { return MissingCause };
                start.gap = true;
            }
            Fact::Linked { commit, session } => {
                if !self.commits.contains_key(commit) || !self.sessions.contains_key(session) {
                    return MissingCause;
                }
                self.claims.insert(id, Claim {
                    id, session: *session, commit: commit.clone(), source: row.source,
                    withdrawn_by: None,
                });
            }
            Fact::Withdrawn { assertion } => {
                let Some(claim) = self.claims.get_mut(assertion) else { return MissingCause };
                if claim.source != row.source { return Invalid; }
                if claim.withdrawn_by.is_some() { return Duplicate; }
                claim.withdrawn_by = Some(id);
            }
            Fact::Extension { cause, .. } => {
                return if self.seen.position(*cause).is_some_and(|i| self.seen.applied[i]) { Opaque } else { MissingCause };
            }
        }
        self.seen.applied[position] = true;
        Applied
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Index;

impl Rule for Index {
    type Input = Record;
    type State = View;
    type Decision = Decision;
    type Effect = ();

    fn transition(&self, view: &mut View, at: At, input: &Record, _: &mut Vec<()>) -> Decision {
        let decision = view.apply(input);
        if !matches!(decision, Decision::Duplicate | Decision::Applied) {
            view.issues.push((at.offset, input.id, decision));
        }
        decision
    }
}
