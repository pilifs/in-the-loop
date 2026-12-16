//! Review many budgets against one ordered baseline. A proposal can change
//! the request limit and a separate threshold on its observed result.
//! A changed request never carries the old result into the comparison.
use super::Policy;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Terms {
    pub budget: Policy,
    pub threshold: f64,
}

/// A group names one bit in each proposal's protection and intent masks.
/// Positions name individual occurrences, even when arguments repeat.
#[derive(Debug, Deserialize)]
pub struct Proposal {
    pub terms: Terms,
    pub protect: u64,
    pub allow: u64,
    pub keep: Vec<u32>,
}

#[derive(Debug, Deserialize)]
pub struct Stage {
    pub explicit: Option<f64>,
    pub before: f64,
    pub elapsed: Option<f64>,
}

#[derive(Debug, Deserialize)]
pub struct Request {
    pub estimate: f64,
    pub explicit: Option<f64>,
    pub ceiling: f64,
    pub before: f64,
    pub stages: Vec<Stage>,
}

#[derive(Debug, Deserialize)]
pub struct Row {
    pub group: u8,
    pub request: Option<Request>,
    /// Independently supported reading and original threshold decision.
    pub signal: Option<(f64, bool)>,
    pub passed: bool,
    /// None when unlinked. Otherwise, whether a changed signal flips a
    /// downstream decision with all its other inputs held fixed.
    pub linked: Option<bool>,
}

#[derive(Debug, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Counts {
    pub preserved: usize,
    pub intended: usize,
    pub unexpected: usize,
    pub unknown: usize,
    pub first: Option<u32>,
    pub first_unexpected: Option<u32>,
    pub open: usize,
    pub changed_steps: usize,
    pub crossings: usize,
    pub crossing_passes: usize,
    pub first_crossing: Option<u32>,
    pub linked_changes: usize,
    pub linked_open: usize,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    Terms,
    Baseline(usize),
    Position(u32),
    TooLarge,
}

impl Terms {
    fn valid(self) -> bool {
        self.budget.valid() && self.threshold.is_finite() && self.threshold > 0.0
    }
}

impl Request {
    fn limit(&self, policy: Policy) -> f64 {
        policy.evaluate(self.estimate, self.explicit, self.ceiling)
    }

    fn valid(&self, policy: Policy) -> bool {
        [self.estimate, self.ceiling, self.before].into_iter().chain(self.explicit).all(valid)
            && self.limit(policy) == self.before
            && self.stages.iter().all(|s| {
                valid(s.before) && s.explicit.is_none_or(valid) && s.elapsed.is_none_or(valid)
                    && s.limit(self.before) == s.before
            })
    }
}

fn valid(n: f64) -> bool {
    n.is_finite() && !n.is_sign_negative()
}

impl Stage {
    fn limit(&self, budget: f64) -> f64 {
        self.explicit.map_or(budget, |n| n.min(budget))
    }
}

pub struct Index {
    original: Terms,
    rows: Vec<Row>,
}

impl Index {
    /// The adapter supplies absent arms for baseline violations. Both
    /// arms may be absent. Never remove a position from the cohort.
    pub fn new(original: Terms, rows: Vec<Row>) -> Result<Self, Error> {
        if !original.valid() {
            return Err(Error::Terms);
        }
        if rows.len() > u32::MAX as usize {
            return Err(Error::TooLarge);
        }
        for (i, row) in rows.iter().enumerate() {
            if row.group >= 64 || row.request.as_ref().is_some_and(|r| !r.valid(original.budget))
                || row.signal.is_some_and(|(value, before)| !valid(value) || (value > original.threshold) != before)
            {
                return Err(Error::Baseline(i));
            }
        }
        Ok(Self { original, rows })
    }

    /// One marker per observation shared by all trials. The hot loop
    /// allocates nothing and skips unchanged stage inventories.
    pub fn sweep(&self, proposals: &[Proposal]) -> Result<Vec<Counts>, Error> {
        let mut kept = vec![0; self.rows.len()];
        let mut results = Vec::with_capacity(proposals.len());
        for (i, proposal) in proposals.iter().enumerate() {
            let terms = proposal.terms;
            if !terms.valid() {
                return Err(Error::Terms);
            }
            for &id in &proposal.keep {
                *kept.get_mut(id as usize).ok_or(Error::Position(id))? = i + 1;
            }
            let budget = terms.budget.multiplier != self.original.budget.multiplier
                || terms.budget.floor != self.original.budget.floor;
            let threshold = terms.threshold != self.original.threshold;
            let mut counts = Counts::default();
            for (j, row) in self.rows.iter().enumerate() {
                let pos = j as u32;
                let group = 1u64 << row.group;
                let protected = kept[j] == i + 1 || proposal.protect & group != 0;
                let mut open = false;
                // A pure threshold edit can use the observed signal even
                // where the original request cannot be reconstructed.
                if row.request.is_none() && (budget || !threshold) {
                    counts.unknown += 1;
                    counts.linked_open += usize::from(row.linked.is_some());
                    continue;
                }
                if !protected && budget {
                    if let Some(req) = &row.request {
                        let limit = req.limit(terms.budget);
                        open = limit != req.before;
                        if open {
                            counts.open += 1;
                            let mut crossing = false;
                            for stage in &req.stages {
                                let after = stage.limit(limit);
                                counts.changed_steps += usize::from(after != stage.before);
                                crossing |= stage.elapsed.is_some_and(|t| after < t && t <= stage.before);
                            }
                            if crossing {
                                counts.crossings += 1;
                                counts.crossing_passes += usize::from(row.passed);
                                counts.first_crossing.get_or_insert(pos);
                            }
                        }
                    }
                }
                let mut changed = open;
                if open || row.signal.is_none() {
                    counts.linked_open += usize::from(row.linked.is_some());
                    if threshold && !open {
                        counts.unknown += 1;
                        continue;
                    }
                } else if let Some((value, before)) = row.signal.filter(|_| threshold && !protected) {
                    changed = (value > terms.threshold) != before;
                    counts.linked_changes += usize::from(changed && row.linked == Some(true));
                }
                if changed {
                    counts.first.get_or_insert(pos);
                    if proposal.allow & group != 0 {
                        counts.intended += 1;
                    } else {
                        counts.unexpected += 1;
                        counts.first_unexpected.get_or_insert(pos);
                    }
                } else {
                    counts.preserved += 1;
                }
            }
            results.push(counts);
        }
        Ok(results)
    }
}
