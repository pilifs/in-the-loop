//! The same admission decisions as the full index, without keeping records,
//! receipts, ignored deliveries or the contents of previous groups.
use super::{payload::{Digest, APPLICATION, DETAIL}, Result};
use crate::Captured;
use itl_engine::journal::tail::Groups;
use itl_standard::{apply, Agent, Archive, Decision, Fact, Id, Oid, Outcome, Present, Record, Source};
use std::{borrow::Cow, collections::{hash_map::Entry, HashMap, HashSet}, io::BufReader};

/// Only an applied observation can cause a private attachment. A rejected
/// first delivery still reserves its ID, even if its cause arrives later.
enum State {
    Unapplied,
    Applied,
    Session,
    Start(Option<Outcome>),
    Link(Source, bool),
}

#[derive(Default)]
struct Causes {
    ids: HashMap<Id, State>,
    parents: HashMap<Oid, Vec<Oid>>,
    agents: HashMap<Id, Agent>,
}

// Duplicate and conflict are indistinguishable for this check. Neither
// changes the present. Stop at delivery instead of retaining the original
// record solely to tell them apart.
struct Repeated;
type Judged<T> = std::result::Result<T, Repeated>;

impl Present for Causes {
    type Error = Repeated;

    fn deliver(&mut self, row: &Record) -> Judged<Option<Record>> {
        match self.ids.entry(row.id) {
            Entry::Occupied(_) => Err(Repeated),
            Entry::Vacant(entry) => { entry.insert(State::Unapplied); Ok(None) }
        }
    }

    fn applied(&self, id: Id) -> Judged<bool> {
        Ok(!matches!(self.ids.get(&id), None | Some(State::Unapplied)))
    }

    fn parents(&self, commit: &Oid) -> Judged<Option<Cow<'_, [Oid]>>> {
        Ok(self.parents.get(commit).map(|parents| Cow::Borrowed(parents.as_slice())))
    }

    fn agent(&self, id: Id) -> Judged<Option<Agent>> { Ok(self.agents.get(&id).copied()) }

    fn session(&self, id: Id) -> Judged<bool> { Ok(matches!(self.ids.get(&id), Some(State::Session))) }

    fn outcome(&self, id: Id) -> Judged<Option<Option<Outcome>>> {
        Ok(match self.ids.get(&id) { Some(State::Start(outcome)) => Some(*outcome), _ => None })
    }

    fn claim(&self, id: Id) -> Judged<Option<(Source, bool)>> {
        Ok(match self.ids.get(&id) { Some(State::Link(source, withdrawn)) => Some((*source, *withdrawn)), _ => None })
    }

    fn accept(&mut self, row: &Record) -> Judged<()> {
        let state = match &row.fact {
            Fact::Observed { commit, parents } => {
                self.parents.entry(commit.clone()).or_insert_with(|| parents.clone());
                State::Applied
            }
            Fact::Session { agent } => { self.agents.insert(agent.id, *agent); State::Session }
            Fact::Started { .. } => State::Start(None),
            Fact::Finished { invocation, outcome } => {
                self.ids.insert(*invocation, State::Start(Some(*outcome)));
                State::Applied
            }
            Fact::Gap { .. } => State::Applied,
            Fact::Linked { .. } => State::Link(row.source, false),
            Fact::Withdrawn { assertion } => {
                self.ids.insert(*assertion, State::Link(row.source, true));
                State::Applied
            }
            Fact::Extension { .. } => unreachable!("extensions stay opaque"),
        };
        self.ids.insert(row.id, state);
        Ok(())
    }
}

/// Read the captured prefix, never a newer tip or a derived lookup table.
/// Return the distinct payloads in order of first accepted reference.
pub(super) fn scan(stream: &str, journal: &Captured) -> Result<(usize, Vec<Digest>)> {
    let mut groups = Groups::all(Archive::identity(stream), Archive, BufReader::new(journal.reader()))?;
    let (mut count, mut causes) = (0, Causes::default());
    let (mut seen, mut named) = (HashSet::new(), Vec::new());
    while groups.reached().0.next < journal.head.next {
        let Some(group) = groups.next() else { break; };
        for event in group?.events {
            if let Ok(Decision::Opaque) = apply(&mut causes, &event.input) {
                if let Fact::Extension { topic: DETAIL | APPLICATION, sha256, .. } = event.input.fact {
                    if seen.insert(sha256) { named.push(sha256); }
                }
            }
        }
        count += 1;
    }
    let (head, end) = groups.reached();
    if head != &journal.head { return Err("history does not reach the exact pinned head".into()); }
    if end != journal.length { return Err("journal continues past the expected head".into()); }
    Ok((count, named))
}
