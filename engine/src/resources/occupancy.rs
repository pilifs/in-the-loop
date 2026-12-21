//! Reconstruct occupancy without guessing how long an unseen release took.
//! One rule slot follows one ordered stream of claims. For observations
//! without a sequence, project only peers forced by strict interval bounds.
use crate::{At, Rule};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
use std::ops::Bound::{Excluded, Unbounded};

/// Admission, start and finish on a common clock. Equality is possible
/// even for ordered events. Release may be arbitrarily later than finish.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Deserialize, Serialize)]
pub struct Clocks(pub Option<i64>, pub Option<i64>, pub Option<i64>);

/// A reservation still active immediately before this admission. An
/// optional value identifies an exact charge interned by the application.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize, Serialize)]
pub struct Active(pub u64, pub Option<u32>);

/// Missing sequence numbers are permitted. The active list must be
/// complete, unique and increasing, including peers with missing receipts.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize, Serialize)]
pub struct Claim {
    pub group: Option<u32>,
    pub clocks: Clocks,
    pub own: Active,
    pub active: Vec<Active>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize, Serialize)]
struct Member {
    entry: Active,
    observed: bool,
    earliest_release: Option<i64>,
}

/// Only the most recent active set, including its new member, survives.
/// A lower bound on admission survives the removal of its last witness.
#[derive(Clone, Debug, Default, PartialEq, Eq, Deserialize, Serialize)]
pub struct State {
    group: Option<u32>,
    members: Vec<Member>,
    floor: Option<i64>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct Occupied {
    pub earliest: Option<i64>,
    /// Known prior sequence numbers in active order.
    pub peers: Vec<u64>,
    pub missing: usize,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Invalid {
    Sequence,
    Identity,
    Membership,
    Reappeared(u64),
    Changed(u64),
    Clocks,
    TooLarge,
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct Ledger;

impl Rule for Ledger {
    type State = State;
    type Input = Claim;
    type Decision = Result<Occupied, Invalid>;
    type Effect = ();

    /// A refused claim leaves the prefix intact. An importer must stop
    /// there. A live caller can supply corrected evidence at a new offset.
    fn transition(&self, state: &mut State, _: At, claim: &Claim, _: &mut Vec<()>) -> Self::Decision {
        let number = claim.own.0;
        let previous = state.members.last().map_or(0, |m| m.entry.0);
        if number <= previous {
            return Err(Invalid::Sequence);
        }
        if previous != 0 && state.group != claim.group {
            return Err(Invalid::Identity);
        }
        let Clocks(at, start, end) = claim.clocks;
        if matches!((start, end), (Some(s), Some(e)) if s > e) {
            return Err(Invalid::Clocks);
        }

        let mut floor = state.floor.max(at);
        let mut remaining = state.members.iter().peekable();
        let mut members = Vec::with_capacity(claim.active.len() + 1);
        let mut peers = Vec::with_capacity(claim.active.len());
        let mut last = 0;
        for &Active(n, charge) in &claim.active {
            if n <= last || n >= number {
                return Err(Invalid::Membership);
            }
            last = n;
            while let Some(old) = remaining.next_if(|m| m.entry.0 < n) {
                floor = floor.max(old.earliest_release);
            }
            let member = if let Some(old) = remaining.next_if(|m| m.entry.0 == n) {
                if matches!((old.entry.1, charge), (Some(a), Some(b)) if a != b) {
                    return Err(Invalid::Changed(n));
                }
                if old.observed {
                    peers.push(n);
                }
                Member { entry: Active(n, charge.or(old.entry.1)), ..*old }
            } else if n <= previous {
                return Err(Invalid::Reappeared(n));
            } else {
                Member { entry: Active(n, charge), observed: false, earliest_release: None }
            };
            members.push(member);
        }
        for old in remaining {
            floor = floor.max(old.earliest_release);
        }
        if [at, start, end].into_iter().flatten().any(|upper| floor > Some(upper)) {
            return Err(Invalid::Clocks);
        }
        members.push(Member { entry: claim.own, observed: true, earliest_release: end.or(start) });
        *state = State { group: claim.group, members, floor };
        Ok(Occupied { earliest: floor, missing: claim.active.len() - peers.len(), peers })
    }
}

/// An unsequenced observation has an optional comparable group. Omit it
/// for unknown identity, a different attempt or an untrusted interval.
/// For claims the first value is the stream rank in the display order.
#[derive(Debug, Deserialize)]
pub enum Record {
    Claim(u32, Claim),
    Interval(Option<u32>, Clocks),
}

impl Record {
    fn order(&self) -> (bool, Option<i64>, Option<(u32, u64)>) {
        let (at, key) = match self {
            Self::Claim(stream, claim) => (claim.clocks.0, Some((*stream, claim.own.0))),
            Self::Interval(_, clocks) => (clocks.0, None),
        };
        (at.is_none(), at, key)
    }
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Projection {
    /// One entry per input. None means even the interval is unavailable.
    /// For sequenced observations, count *all* active entries for demand.
    pub peers: Vec<Option<Vec<u32>>>,
    /// Strictly positive spans starting at admission, grouped by time
    /// and identity. The first input breaks ties between simultaneous groups.
    pub ties: Vec<Vec<u32>>,
    /// Presentation order only. No clock tie establishes priority.
    pub order: Vec<u32>,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Error(pub usize, pub Invalid);

/// Restore claim order independently of arrival order. Cold interval
/// queries cost O(log n + k) before sorting their k answers by input ID.
/// Bound the total size before materializing a possible quadratic result.
pub fn project(records: &[Record], mut links: usize) -> Result<Projection, Error> {
    if records.len() > u32::MAX as usize {
        return Err(Error(0, Invalid::TooLarge));
    }
    let mut peers = vec![None; records.len()];
    let mut claims = Vec::new();
    let mut starts = Vec::new();
    let mut admissions = Vec::new();
    let mut simultaneous = Vec::new();
    for (index, record) in records.iter().enumerate() {
        let i = index as u32;
        match record {
            Record::Claim(stream, claim) => claims.push((*stream, claim.own.0, i)),
            Record::Interval(Some(group), Clocks(Some(at), Some(start), Some(end)))
                if at <= start && start <= end =>
            {
                starts.push((*group, *start, *end, i));
                admissions.push((*group, *at, *start, i));
                if at == start && start < end {
                    simultaneous.push((*at, *group, i));
                }
            }
            _ => (),
        }
    }

    claims.sort_unstable();
    for slice in claims.chunk_by(|a, b| a.0 == b.0) {
        let mut state = State::default();
        for &(run, _, i) in slice {
            let Record::Claim(_, claim) = &records[i as usize] else { unreachable!() };
            let at = At { run, offset: i as u64 };
            let seen = Ledger.transition(&mut state, at, claim, &mut Vec::new())
                .map_err(|reason| Error(i as usize, reason))?;
            links = links.checked_sub(seen.peers.len()).ok_or(Error(i as usize, Invalid::TooLarge))?;
            peers[i as usize] = Some(seen.peers.into_iter().map(|n| {
                slice[slice.partition_point(|c| c.1 < n)].2
            }).collect());
        }
    }

    starts.sort_unstable();
    admissions.sort_unstable();
    let mut next = starts.into_iter().peekable();
    let mut ends = BTreeSet::new();
    let mut previous = None;
    for (group, at, start, i) in admissions {
        if previous != Some(group) {
            ends.clear();
            previous = Some(group);
        }
        while let Some((g, _, end, id)) = next.next_if(|&(g, t, _, _)| (g, t) < (group, at)) {
            if g == group {
                ends.insert((end, id));
            }
        }
        let mut overlap = Vec::new();
        for &(_, id) in ends.range((Excluded((start, u32::MAX)), Unbounded)) {
            links = links.checked_sub(1).ok_or(Error(i as usize, Invalid::TooLarge))?;
            overlap.push(id);
        }
        overlap.sort_unstable();
        peers[i as usize] = Some(overlap);
    }

    simultaneous.sort_unstable();
    let mut ties: Vec<Vec<u32>> = simultaneous.chunk_by(|a, b| (a.0, a.1) == (b.0, b.1))
        .filter(|group| group.len() > 1)
        .map(|group| group.iter().map(|e| e.2).collect()).collect();
    ties.sort_unstable_by_key(|members| (records[members[0] as usize].order().1, members[0]));
    let mut order: Vec<_> = (0..records.len() as u32).collect();
    order.sort_unstable_by_key(|&i| (records[i as usize].order(), i));
    Ok(Projection { peers, ties, order })
}
