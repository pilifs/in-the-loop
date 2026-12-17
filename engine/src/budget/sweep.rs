//! Review many budgets against one ordered baseline. A proposal can change
//! the request limit and a separate threshold on its observed result.
//! A changed request never carries the old result into the comparison.
pub mod window;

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
                    && s.compare(self.before).0 == s.before
            })
    }
}

fn valid(n: f64) -> bool {
    n.is_finite() && !n.is_sign_negative()
}

impl Stage {
    fn compare(&self, budget: f64) -> (f64, bool, bool) {
        let explicit = self.explicit.is_some_and(|n| n <= budget);
        let limit = self.explicit.map_or(budget, |n| n.min(budget));
        (limit, explicit, self.elapsed.is_some_and(|t| limit < t && t <= self.before))
    }
}

pub struct Index {
    original: Terms,
    rows: Vec<Row>,
}

/// A difference in the decision and a difference in the evidence needed
/// to support that decision are independent.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Outcome {
    Unknown,
    Preserved,
    Intended,
    Unexpected,
}

#[derive(Debug)]
pub struct Decision<'a> {
    pub outcome: Outcome,
    pub protected: bool,
    pub open: bool,
    pub signal: Option<bool>,
    pub limit: Option<(f64, super::Source)>,
    parts: &'a [Stage],
}

impl Decision<'_> {
    /// (effective limit, explicit operand won, historical crossing).
    /// Stages are visible only when the request could be compared.
    pub fn stages(&self) -> impl ExactSizeIterator<Item = (f64, bool, bool)> + '_ {
        let budget = self.limit.map_or(0.0, |(value, _)| value);
        self.parts.iter().map(move |s| s.compare(budget))
    }
}

impl Index {
    /// Strict import for a projection the adapter has already checked.
    pub fn new(original: Terms, rows: Vec<Row>) -> Result<Self, Error> {
        let (index, violations) = Self::audit(original, rows)?;
        if let Some(&i) = violations.first() {
            return Err(Error::Baseline(i as usize));
        }
        Ok(index)
    }

    /// Check both arms before any proposal. Keep contradictory readings
    /// in position but withhold both arms from every subsequent comparison.
    /// The caller must report those violations alongside the gap counts.
    pub fn audit(original: Terms, mut rows: Vec<Row>) -> Result<(Self, Vec<u32>), Error> {
        if !original.valid() {
            return Err(Error::Terms);
        }
        if rows.len() > u32::MAX as usize {
            return Err(Error::TooLarge);
        }
        let mut violations = Vec::new();
        for (i, row) in rows.iter_mut().enumerate() {
            if row.group >= 64 {
                return Err(Error::Baseline(i));
            }
            if row.request.as_ref().is_some_and(|r| !r.valid(original.budget))
                || row.signal.is_some_and(|(value, before)| !valid(value) || (value > original.threshold) != before)
            {
                violations.push(i as u32);
                row.request = None;
                row.signal = None;
            }
        }
        Ok((Self { original, rows }, violations))
    }

    /// Emit one decision per position, in the original order. Invalid
    /// proposals are rejected before the first callback.
    pub fn review(
        &self, proposal: &Proposal, emit: impl FnMut(Decision<'_>),
    ) -> Result<Counts, Error> {
        self.compare::<true>(proposal, &mut vec![0; self.rows.len()], 1, emit, |_, _, _| {})
    }

    /// One marker per observation shared by all trials. The hot loop
    /// allocates nothing and skips unchanged stage inventories.
    pub fn sweep(&self, proposals: &[Proposal]) -> Result<Vec<Counts>, Error> {
        self.sweep_stages(proposals, |_, _, _, _| {})
    }

    /// Project the positions of changed requests and unavailable original
    /// requests straight into a dependent comparison. A change to a signal
    /// alone never invalidates a request. A missing signal can still hide
    /// the request in a signal-only review. Reuse scratch across trials.
    pub fn sweep_requests<T>(
        &self, proposals: &[Proposal], mut project: impl FnMut(&[u32], &[u32]) -> T,
    ) -> Result<Vec<(Counts, T)>, Error> {
        let mut kept = vec![0; self.rows.len()];
        let mut changed = Vec::new();
        let mut missing = Vec::new();
        proposals.iter().enumerate().map(|(i, p)| {
            changed.clear();
            missing.clear();
            let mut pos = 0;
            let counts = self.compare::<true>(p, &mut kept, i + 1, |decision| {
                if decision.open {
                    changed.push(pos);
                } else if decision.limit.is_none() {
                    missing.push(pos);
                }
                pos += 1;
            }, |_, _, _| {})?;
            Ok((counts, project(&changed, &missing)))
        }).collect()
    }

    /// Number of original occurrences, including unsupported ones.
    pub fn occurrences(&self) -> usize {
        self.rows.len()
    }

    /// As in sweep, also visit each changed stage in proposal, row and
    /// stage order. The final argument is its new effective limit. Discard
    /// all observations on error, including those for earlier proposals.
    pub fn sweep_stages(
        &self, proposals: &[Proposal], mut visit: impl FnMut(usize, u32, usize, f64),
    ) -> Result<Vec<Counts>, Error> {
        let mut kept = vec![0; self.rows.len()];
        proposals.iter().enumerate().map(|(i, p)| {
            self.compare::<false>(p, &mut kept, i + 1, |_| {}, |row, stage, after| {
                visit(i, row, stage, after)
            })
        }).collect()
    }

    fn compare<const DETAIL: bool>(
        &self, proposal: &Proposal, kept: &mut [usize], mark: usize, mut emit: impl FnMut(Decision<'_>),
        mut stage_changed: impl FnMut(u32, usize, f64),
    ) -> Result<Counts, Error> {
        let terms = proposal.terms;
        if !terms.valid() {
            return Err(Error::Terms);
        }
        for &id in &proposal.keep {
            *kept.get_mut(id as usize).ok_or(Error::Position(id))? = mark;
        }
        let budget = terms.budget.multiplier != self.original.budget.multiplier
            || terms.budget.floor != self.original.budget.floor;
        let threshold = terms.threshold != self.original.threshold;
        let mut counts = Counts::default();
        for (j, row) in self.rows.iter().enumerate() {
            let pos = j as u32;
            let group = 1u64 << row.group;
            let protected = kept[j] == mark || proposal.protect & group != 0;
            let candidate = if protected { self.original } else { terms };
            let mut d = Decision {
                outcome: Outcome::Unknown, protected, open: false, signal: None, limit: None, parts: &[],
            };
            // A pure threshold edit needs only the signal. A combined
            // edit must check the request first, even if the signal is
            // absent. In that case a changed request is still observable.
            let missing = if !budget && threshold { row.signal.is_none() } else { row.request.is_none() };
            if missing {
                counts.unknown += 1;
                counts.linked_open += usize::from(row.linked.is_some());
                emit(d);
                continue;
            }
            if DETAIL || (budget && !protected) {
                if let Some(req) = &row.request {
                    let limit = candidate.budget.select(req.estimate, req.explicit, req.ceiling);
                    d.limit = Some(limit);
                    d.parts = &req.stages;
                    d.open = limit.0 != req.before;
                    if d.open {
                        counts.open += 1;
                        let mut crossing = false;
                        for (i, stage) in req.stages.iter().enumerate() {
                            let (after, _, crossed) = stage.compare(limit.0);
                            if after != stage.before {
                                counts.changed_steps += 1;
                                stage_changed(pos, i, after);
                            }
                            crossing |= crossed;
                        }
                        if crossing {
                            counts.crossings += 1;
                            counts.crossing_passes += usize::from(row.passed);
                            counts.first_crossing.get_or_insert(pos);
                        }
                    }
                }
            }
            let mut changed = d.open;
            if d.open || row.signal.is_none() {
                counts.linked_open += usize::from(row.linked.is_some());
                if threshold && !d.open {
                    counts.unknown += 1;
                    emit(d);
                    continue;
                }
            } else if let Some((value, before)) = row.signal {
                let after = value > candidate.threshold;
                d.signal = Some(after);
                changed = after != before;
                counts.linked_changes += usize::from(changed && row.linked == Some(true));
            }
            if changed {
                counts.first.get_or_insert(pos);
                if proposal.allow & group != 0 {
                    counts.intended += 1;
                    d.outcome = Outcome::Intended;
                } else {
                    counts.unexpected += 1;
                    counts.first_unexpected.get_or_insert(pos);
                    d.outcome = Outcome::Unexpected;
                }
            } else {
                counts.preserved += 1;
                d.outcome = Outcome::Preserved;
            }
            emit(d);
        }
        Ok(counts)
    }
}
