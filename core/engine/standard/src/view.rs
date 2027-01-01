//! One derived index per repository. No clocks or I/O during replay. The rule does not know where the
//! present is kept, so a store that only looks up single records decides exactly like a full replay.
use crate::{Agent, Fact, Id, Oid, Outcome, Record, Source};
use itl_engine::{At, Rule};
use std::{borrow::Cow, collections::{hash_map::Entry, BTreeMap, HashMap}, convert::Infallible};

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
}

/// The part of the present that a new record is judged by. [View] keeps all of it in memory. A store
/// can keep it in rows and read only what the record names.
pub trait Present {
    type Error;
    /// Keep the first delivery of a record. If there was one before, return that instead.
    fn deliver(&mut self, row: &Record) -> Result<Option<Record>, Self::Error>;
    /// Whether this record was applied. Only then can it cause an extension.
    fn applied(&self, id: Id) -> Result<bool, Self::Error>;
    fn parents(&self, commit: &Oid) -> Result<Option<Cow<'_, [Oid]>>, Self::Error>;
    fn agent(&self, id: Id) -> Result<Option<Agent>, Self::Error>;
    /// Whether this record opened a session.
    fn session(&self, id: Id) -> Result<bool, Self::Error>;
    /// How an applied start ended, if it did.
    fn outcome(&self, invocation: Id) -> Result<Option<Option<Outcome>>, Self::Error>;
    /// Who linked a session to a commit, and whether that was withdrawn.
    fn claim(&self, assertion: Id) -> Result<Option<(Source, bool)>, Self::Error>;
    /// The record that was just delivered is now part of the present.
    fn accept(&mut self, row: &Record) -> Result<(), Self::Error>;
}

/// Judge the next record of a history, and keep what follows from it.
pub fn apply<P: Present>(present: &mut P, row: &Record) -> Result<Decision, P::Error> {
    use Decision::*;
    if let Some(first) = present.deliver(row)? { return Ok(if first == *row { Duplicate } else { Conflict }); }
    if !row.valid() { return Ok(Invalid); }
    let decision = match &row.fact {
        Fact::Observed { commit, parents } => match present.parents(commit)? {
            Some(previous) if *previous != **parents => Conflict,
            _ => Applied,
        },
        Fact::Session { agent } => match present.agent(agent.id)? {
            Some(known) if known != *agent => Conflict,
            _ => Applied,
        },
        Fact::Started { session, base, .. } => {
            let known = present.session(*session)? && match base {
                Some(oid) => present.parents(oid)?.is_some(),
                None => true,
            };
            if known { Applied } else { MissingCause }
        }
        Fact::Finished { invocation, outcome } => match present.outcome(*invocation)? {
            None => MissingCause,
            Some(None) => Applied,
            Some(Some(first)) => if first == *outcome { Duplicate } else { Conflict },
        },
        Fact::Gap { invocation } => if present.outcome(*invocation)?.is_some() { Applied } else { MissingCause },
        Fact::Linked { commit, session } => {
            if present.parents(commit)?.is_some() && present.session(*session)? { Applied } else { MissingCause }
        }
        Fact::Withdrawn { assertion } => match present.claim(*assertion)? {
            None => MissingCause,
            Some((source, _)) if source != row.source => Invalid,
            Some((_, true)) => Duplicate,
            Some((_, false)) => Applied,
        },
        Fact::Extension { cause, .. } => if present.applied(*cause)? { Opaque } else { MissingCause },
    };
    if decision == Applied { present.accept(row)?; }
    Ok(decision)
}

// Only the index can deliver or accept a record in a View. Exposing those
// methods on View itself would let a caller skip the rule and its issues.
struct Updating<'a>(&'a mut View);

impl Present for Updating<'_> {
    type Error = Infallible;

    // One probe both finds an earlier delivery and keeps this one.
    fn deliver(&mut self, row: &Record) -> Result<Option<Record>, Infallible> {
        match self.0.seen.at.entry(row.id) {
            Entry::Occupied(first) => return Ok(Some(self.0.seen.rows[*first.get()].clone())),
            Entry::Vacant(slot) => { slot.insert(self.0.seen.rows.len()); }
        }
        self.0.seen.rows.push(row.clone());
        self.0.seen.applied.push(false);
        Ok(None)
    }

    fn applied(&self, id: Id) -> Result<bool, Infallible> {
        Ok(self.0.seen.position(id).is_some_and(|i| self.0.seen.applied[i]))
    }

    fn parents(&self, commit: &Oid) -> Result<Option<Cow<'_, [Oid]>>, Infallible> {
        Ok(View::parents(self.0, commit).map(Cow::Borrowed))
    }

    fn agent(&self, id: Id) -> Result<Option<Agent>, Infallible> { Ok(self.0.agents.get(&id).copied()) }

    fn session(&self, id: Id) -> Result<bool, Infallible> { Ok(self.0.sessions.contains_key(&id)) }

    fn outcome(&self, invocation: Id) -> Result<Option<Option<Outcome>>, Infallible> {
        Ok(self.0.invocations.get(&invocation).map(|start| start.outcome))
    }

    fn claim(&self, assertion: Id) -> Result<Option<(Source, bool)>, Infallible> {
        Ok(self.0.claims.get(&assertion).map(|claim| (claim.source, claim.withdrawn_by.is_some())))
    }

    fn accept(&mut self, row: &Record) -> Result<(), Infallible> {
        let id = row.id;
        match &row.fact {
            Fact::Observed { commit, parents } => { self.0.commits.insert(commit.clone(), parents.clone()); }
            Fact::Session { agent } => {
                self.0.agents.insert(agent.id, *agent);
                self.0.sessions.insert(id, *agent);
            }
            Fact::Started { session, at_ms, base, instructions } => {
                self.0.starts.push(id);
                self.0.invocations.insert(id, Invocation {
                    id, session: *session, at_ms: *at_ms, base: base.clone(),
                    instructions: *instructions, outcome: None, gap: false,
                });
            }
            Fact::Finished { invocation, outcome } => {
                if let Some(start) = self.0.invocations.get_mut(invocation) { start.outcome = Some(*outcome); }
            }
            Fact::Gap { invocation } => {
                if let Some(start) = self.0.invocations.get_mut(invocation) { start.gap = true; }
            }
            Fact::Linked { commit, session } => {
                self.0.claims.insert(id, Claim {
                    id, session: *session, commit: commit.clone(), source: row.source,
                    withdrawn_by: None,
                });
            }
            Fact::Withdrawn { assertion } => {
                if let Some(claim) = self.0.claims.get_mut(assertion) { claim.withdrawn_by = Some(id); }
            }
            // It stays opaque, so it is never accepted.
            Fact::Extension { .. } => {}
        }
        if let Some(last) = self.0.seen.applied.last_mut() { *last = true; }
        Ok(())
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
        let Ok(decision) = apply(&mut Updating(view), input);
        if !matches!(decision, Decision::Duplicate | Decision::Applied) {
            view.issues.push((at.offset, input.id, decision));
        }
        decision
    }
}
