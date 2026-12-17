//! Reconcile an inventory against expected records. Never break a tie
//! with input order or assign a record on the strength of its key alone.
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

/// Location, subject and exact content commitment. An absent commitment
/// means the source could not establish or read the required bytes.
#[derive(Debug, Deserialize)]
pub struct Record(pub String, pub String, pub Option<String>);

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize)]
pub enum Status {
    Matched,
    Missing,
    Unexpected,
    Ambiguous,
    Unbound,
    Unreadable,
    WrongSubject,
    Conflict,
}

#[derive(Default)]
struct Entry {
    expected: Option<usize>,
    observed: Option<usize>,
    ambiguous: bool,
}

/// Return one disposition per input on each side, in its original order.
/// Repeated keys on either side disqualify every occurrence at that key.
/// Distinct records may share a subject. Unknown commitments never match.
pub fn check(expected: &[Record], observed: &[Record]) -> (Vec<Status>, Vec<Status>) {
    use Status::*;
    let mut entries = HashMap::<&str, Entry>::with_capacity(expected.len().max(observed.len()));
    for (i, row) in expected.iter().enumerate() {
        let e = entries.entry(&row.0).or_default();
        e.ambiguous |= e.expected.replace(i).is_some();
    }
    for (i, row) in observed.iter().enumerate() {
        let e = entries.entry(&row.0).or_default();
        e.ambiguous |= e.observed.replace(i).is_some();
    }
    let classify = |key: &str| {
        let e = &entries[key];
        if key.is_empty() || e.ambiguous {
            return Ambiguous;
        }
        let left = e.expected.map(|i| &expected[i]);
        let right = e.observed.map(|i| &observed[i]);
        let valid = |r: &Record| !r.1.is_empty() && r.2.as_ref().is_some_and(|s| !s.is_empty());
        match (left, right) {
            (_, Some(r)) if !valid(r) => Unreadable,
            (Some(l), _) if !valid(l) => Unbound,
            (_, None) => Missing,
            (None, _) => Unexpected,
            (Some(l), Some(r)) if l.1 != r.1 => WrongSubject,
            (Some(l), Some(r)) if l.2 != r.2 => Conflict,
            _ => Matched,
        }
    };
    let statuses = |rows: &[Record]| rows.iter().map(|r| classify(&r.0)).collect();
    (statuses(expected), statuses(observed))
}

pub(crate) fn agree<C: Eq>(expected: &Option<C>, observed: &Option<C>) -> Result<(), Status> {
    match (expected, observed) {
        (Some(a), Some(b)) if a == b => Ok(()),
        (Some(_), Some(_)) => Err(Status::Conflict),
        _ => Err(Status::Unreadable),
    }
}

/// Bind any number of downstream observations to each *unique* source
/// occurrence. None omits a key. A present key with an absent context
/// still participates in ambiguity checks. Never resolve competing
/// sources by selecting whichever one agrees with a consumer.
pub fn origins<K: Eq + std::hash::Hash, C: Eq>(
    sources: &[Option<(K, Option<C>)>],
    references: &[Option<(K, Option<C>)>],
) -> Vec<Result<usize, Status>> {
    let mut positions = HashMap::with_capacity(sources.len());
    for (i, source) in sources.iter().enumerate() {
        if let Some((key, context)) = source {
            positions.entry(key).and_modify(|v| *v = None).or_insert(Some((i, context)));
        }
    }
    references.iter().map(|reference| {
        let (key, observed) = reference.as_ref().ok_or(Status::Unbound)?;
        let (i, expected) = positions.get(key).ok_or(Status::Missing)?.ok_or(Status::Ambiguous)?;
        agree(expected, observed).map(|()| i)
    }).collect()
}
