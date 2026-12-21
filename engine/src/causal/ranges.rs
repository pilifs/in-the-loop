//! All integer proposals in a single pass over shared contexts. A step
//! can use its historical inputs on one interval and agree on a subinterval.
//! Its own predicate can split the input interval at most once.
use super::{join, Invalid, Step, Test};
use std::collections::{BTreeMap, BTreeSet};

/// The three classes of a scalar decision, without its cause path.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Outcome {
    Same,
    Changed,
    Dependent,
}

/// One maximal inclusive range with identical decisions. Changes are
/// (zero-based index into the steps, new outcome) in occurrence order.
/// The first range supplies all outcomes, even for read-only steps.
#[derive(Debug, PartialEq, Eq)]
pub struct Region {
    pub first: u64,
    pub last: u64,
    pub changes: Vec<(usize, Outcome)>,
}

#[derive(Clone, Copy)]
struct Interval(u64, u64);

impl Interval {
    const EMPTY: Self = Self(1, 0);

    fn intersect(self, other: Self) -> Self {
        Self(self.0.max(other.0), self.1.min(other.1))
    }

    fn contains(self, n: u64) -> bool {
        self.0 <= n && n <= self.1
    }
}

impl Test {
    fn matching(self) -> Interval {
        match self {
            Self::Same => Interval(0, u64::MAX),
            Self::Changed => Interval::EMPTY,
            Self::AtLeast(value, true) => Interval(0, value),
            Self::AtLeast(u64::MAX, false) => Interval::EMPTY,
            Self::AtLeast(value, false) => Interval(value + 1, u64::MAX),
        }
    }

    pub(super) fn agrees(self, bound: u64) -> bool {
        self.matching().contains(bound)
    }
}

/// Partition all bounds from first through last. Each step contributes
/// at most four entries across the entire output. Work is logarithmic in
/// the number of contexts per access and distinct boundaries per entry.
/// No array is indexed by a context ID, a position or a candidate bound.
pub fn regions(steps: &[Step], first: u64, last: u64) -> Result<Vec<Region>, Invalid> {
    if first > last {
        return Err(Invalid::Order);
    }
    let mut contexts = BTreeMap::new();
    let mut cuts = BTreeMap::new();
    cuts.insert(first, Vec::with_capacity(steps.len()));
    let mut pos = 0;
    for (i, step) in steps.iter().enumerate() {
        if step.position <= pos {
            return Err(Invalid::Order);
        }
        pos = step.position;
        let mut emit = |at, outcome| cuts.entry(at).or_default().push((i, outcome));
        join(
            &mut contexts,
            step.reads.iter().copied(),
            step.writes.iter().copied(),
            Interval::intersect,
            |prior| {
                let span @ Interval(lo, hi) = prior.unwrap_or(Interval(first, last));
                if lo > hi {
                    emit(first, Outcome::Dependent);
                    return ((), Some(Interval::EMPTY));
                }
                if first < lo {
                    emit(first, Outcome::Dependent);
                }
                let kept @ Interval(a, b) = span.intersect(step.test.matching());
                if a > b {
                    emit(lo, Outcome::Changed);
                } else {
                    if lo < a {
                        emit(lo, Outcome::Changed);
                    }
                    emit(a, Outcome::Same);
                    if b < hi {
                        emit(b + 1, Outcome::Changed);
                    }
                }
                if hi < last {
                    emit(hi + 1, Outcome::Dependent);
                }
                ((), Some(kept))
            },
        );
    }
    let mut result = Vec::with_capacity(cuts.len());
    let mut iter = cuts.into_iter().peekable();
    while let Some((first, changes)) = iter.next() {
        let last = iter.peek().map_or(last, |(next, _)| next - 1);
        result.push(Region { first, last, changes });
    }
    Ok(result)
}

/// Counts and the first marked journal position on one decision region.
/// Equal counts do not imply equal decisions.
#[derive(Debug, PartialEq, Eq)]
pub struct Summary<const N: usize> {
    pub first: u64,
    pub last: u64,
    pub totals: [u64; N],
    pub earliest: Option<u64>,
}

/// Project arbitrary integer measures onto each region without replaying
/// its unchanged rows. The adapter supplies a pure mapping from an event
/// index and outcome to a marker and contributions (e.g. attached costs).
pub fn survey<const N: usize>(
    steps: &[Step],
    first: u64,
    last: u64,
    score: impl Fn(usize, Outcome) -> (bool, [u64; N]),
) -> Result<Vec<Summary<N>>, Invalid> {
    let ranges = regions(steps, first, last)?;
    let mut result = Vec::with_capacity(ranges.len());
    let mut active = BTreeSet::new();
    let mut previous = vec![None; steps.len()];
    let mut totals = [0u64; N];
    for Region { first, last, changes } in ranges {
        // Remove all outgoing contributions before adding any new ones.
        // At the same boundary a full u64 weight may change hands.
        for &(i, _) in &changes {
            if let Some(old) = previous[i] {
                let (marked, weights) = score(i, old);
                if marked {
                    active.remove(&steps[i].position);
                }
                for (total, value) in totals.iter_mut().zip(weights) {
                    *total = total.checked_sub(value).ok_or(Invalid::Overflow)?;
                }
            }
        }
        for (i, outcome) in changes {
            previous[i] = Some(outcome);
            let (marked, weights) = score(i, outcome);
            if marked {
                active.insert(steps[i].position);
            }
            for (total, value) in totals.iter_mut().zip(weights) {
                *total = total.checked_add(value).ok_or(Invalid::Overflow)?;
            }
        }
        result.push(Summary { first, last, totals, earliest: active.first().copied() });
    }
    Ok(result)
}
