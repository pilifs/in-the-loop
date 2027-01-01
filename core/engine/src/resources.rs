//! Compare resource ceilings over independent observed reservations. The
//! inputs describe the demand visible at each decision, never a forecast
//! of releases or a rescheduled queue. Bits 0..2 denote slots, rate, size.
pub mod admissions;
pub mod ledger;
pub mod occupancy;
mod protect;
pub use protect::{Covered, Peaks, Trial, Witness};

use crate::{At, Rule};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

pub const SLOTS: u8 = 1;
pub const RATE: u8 = 2;
pub const SIZE: u8 = 4;
pub const ALL: u8 = SLOTS | RATE | SIZE;

#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq)]
pub struct Resources {
    pub slots: u64,
    pub rate: f64,
    pub size: u64,
}

impl Resources {
    fn valid(self) -> bool {
        self.slots > 0 && self.size > 0 && self.rate.is_finite() && self.rate > 0.0
    }

    fn exceeded(self, limit: Self, single: f64, tolerance: f64) -> u8 {
        let mut gates = 0;
        if self.slots > limit.slots { gates |= SLOTS; }
        if single > limit.rate || self.rate > limit.rate + tolerance { gates |= RATE; }
        if self.size > limit.size { gates |= SIZE; }
        gates
    }

    fn restrict(self, other: Self) -> Self {
        Self {
            slots: self.slots.min(other.slots),
            rate: self.rate.min(other.rate),
            size: self.size.min(other.size),
        }
    }
}

/// `single` is checked strictly even when sums allow a tolerance. A
/// tightened dimension must be exact before a fit establishes preservation.
/// Two independent labels support lower bounds on overlapping populations.
#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq)]
pub struct Observation {
    pub limit: Resources,
    pub need: Resources,
    pub single: f64,
    pub exact: u8,
    pub labels: [bool; 2],
}

/// One simultaneous set. Each member contributes one slot, its own rate
/// rounded down to whole units, and all its bytes beyond the common base.
#[derive(Debug, Deserialize)]
pub struct Tie {
    pub base: Resources,
    pub members: Vec<u32>,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub enum Error {
    Invalid,
    Baseline(usize),
    Tie(usize),
    TooManyStates,
}

pub struct Index {
    tolerance: f64,
    rows: Vec<Option<Observation>>,
    ties: Vec<(Tie, Resources)>,
}

#[derive(Debug, Default, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Summary {
    pub preserved: usize,
    pub unknown: usize,
    pub first: Option<u64>,
    pub gates: [usize; 3],
    pub multiple: usize,
    /// Each triple counts all occurrences, label 0 and label 1, in order.
    pub changed: [usize; 3],
    pub extra: [usize; 3],
}

#[derive(Debug, Default, PartialEq, Eq, Serialize)]
pub struct Report {
    pub summary: Summary,
    /// Zero is unknown, 8 is preserved, otherwise a mask of exceeded gates.
    pub decisions: Vec<u8>,
    /// Additional conflicts that cannot be assigned to individual members.
    pub ties: Vec<(usize, [usize; 3])>,
}

pub const PRESERVED: u8 = 8;

impl Observation {
    fn valid(&self, tolerance: f64) -> bool {
        self.limit.valid() && self.need.valid() && self.exact & !ALL == 0
            && self.single.is_finite() && self.single >= 0.0 && self.single <= self.need.rate
            && self.need.exceeded(self.limit, self.single, tolerance) == 0
    }
}

/// Apply the same independent admission test online or to a compiled tape.
/// A stricter ceiling tests a recorded demand. No resource is allocated.
/// Unordered groups need the additional bounds computed by Index.
#[derive(Clone, Copy, Serialize)]
pub struct Gate {
    cap: Resources,
    tolerance: f64,
}

impl Gate {
    pub fn new(cap: Resources, tolerance: f64) -> Result<Self, Error> {
        if !cap.valid() || !tolerance.is_finite() || tolerance < 0.0 {
            return Err(Error::Invalid);
        }
        Ok(Self { cap, tolerance })
    }

    fn record(&self, counts: &mut Summary, position: u64, row: &Option<Observation>) -> u8 {
        if let Some(r) = row {
            // The original limits already admitted the observed demand.
            // Only a restriction can introduce a conflict.
            let hit = r.need.exceeded(self.cap, r.single, self.tolerance);
            if hit != 0 {
                counts.first.get_or_insert(position);
                counts.changed[0] += 1;
                counts.changed[1] += usize::from(r.labels[0]);
                counts.changed[2] += usize::from(r.labels[1]);
                counts.multiple += usize::from(hit.count_ones() > 1);
                for (bit, n) in counts.gates.iter_mut().enumerate() {
                    *n += usize::from(hit & (1 << bit) != 0);
                }
                return hit;
            }
            if r.limit.exceeded(self.cap, 0.0, 0.0) & !r.exact == 0 {
                counts.preserved += 1;
                return PRESERVED;
            }
        }
        counts.unknown += 1;
        0
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub struct InvalidObservation;

impl Rule for Gate {
    type State = Summary;
    type Input = Option<Observation>;
    type Decision = Result<u8, InvalidObservation>;
    type Effect = ();

    fn transition(&self, counts: &mut Summary, at: At, row: &Self::Input, _: &mut Vec<()>) -> Self::Decision {
        if row.is_some_and(|r| !r.valid(self.tolerance)) {
            return Err(InvalidObservation);
        }
        Ok(self.record(counts, at.offset, row))
    }
}

impl Index {
    /// A missing observation counts as unknown in every query. An invalid
    /// supplied baseline or overlapping simultaneous sets invalidate the index.
    pub fn new(tolerance: f64, rows: Vec<Option<Observation>>, ties: Vec<Tie>) -> Result<Self, Error> {
        if !tolerance.is_finite() || tolerance < 0.0 || rows.len() > u32::MAX as usize {
            return Err(Error::Invalid);
        }
        for (i, row) in rows.iter().enumerate() {
            if row.is_some_and(|r| !r.valid(tolerance)) {
                return Err(Error::Baseline(i));
            }
        }
        let mut compiled = Vec::with_capacity(ties.len());
        let mut used = vec![false; rows.len()];
        for (i, group) in ties.into_iter().enumerate() {
            let error = || Error::Tie(i);
            let base = group.base;
            if group.members.len() < 2 || base.rate < 0.0 || base.rate.fract() != 0.0 {
                return Err(error());
            }
            let mut demand = base;
            let mut whole = base.rate as u64;
            let mut limit = None;
            for &member in &group.members {
                let n = member as usize;
                let r = rows.get(n).and_then(Option::as_ref).ok_or_else(error)?;
                if used[n] || r.exact != 0 || limit.is_some_and(|l| l != r.limit)
                    || base.slots.checked_add(1) != Some(r.need.slots)
                    || base.rate + r.single != r.need.rate || base.size > r.need.size
                {
                    return Err(error());
                }
                used[n] = true;
                limit = Some(r.limit);
                demand.slots = demand.slots.checked_add(1).ok_or_else(error)?;
                whole = whole.checked_add(r.single as u64).ok_or_else(error)?;
                demand.rate = whole as f64;
                demand.size = demand.size.checked_add(r.need.size - base.size).ok_or_else(error)?;
                if whole > 1u64 << 53 || demand.exceeded(r.limit, 0.0, tolerance) != 0 {
                    return Err(error());
                }
            }
            compiled.push((group, demand));
        }
        Ok(Self { tolerance, rows, ties: compiled })
    }

    pub fn review(&self, cap: Resources) -> Result<Report, Error> {
        let mut report = Report::default();
        self.evaluate(cap, &mut report)?;
        Ok(report)
    }

    /// Retain one decision buffer across all alternatives. No matrix of
    /// decisions proportional to rows times alternatives is constructed.
    pub fn sweep(&self, caps: &[Resources]) -> Result<Vec<Summary>, Error> {
        let mut report = Report::default();
        caps.iter().map(|&cap| {
            self.evaluate(cap, &mut report)?;
            Ok(std::mem::take(&mut report.summary))
        }).collect()
    }

    fn evaluate(&self, cap: Resources, report: &mut Report) -> Result<(), Error> {
        if !cap.valid() { return Err(Error::Invalid); }
        report.decisions.clear();
        report.ties.clear();
        let counts = &mut report.summary;
        let gate = Gate { cap, tolerance: self.tolerance };
        report.decisions.extend(self.rows.iter().enumerate()
            .map(|(i, row)| gate.record(counts, i as u64, row)));

        let mut jobs = Vec::new();
        let mut scratch = Packing::default();
        for (i, (tie, demand)) in self.ties.iter().enumerate() {
            if demand.exceeded(cap, 0.0, self.tolerance) == 0 { continue; }
            let limit = self.rows[tie.members[0] as usize].unwrap().limit.restrict(cap);
            let mut extra = [0; 3];
            for (subset, n) in extra.iter_mut().enumerate() {
                jobs.clear();
                for &member in &tie.members {
                    let pos = member as usize;
                    let row = self.rows[pos].unwrap();
                    if report.decisions[pos] & ALL == 0 && (subset == 0 || row.labels[subset - 1]) {
                        jobs.push((row.single as u64, row.need.size - tie.base.size));
                    }
                }
                *n = scratch.excess(&jobs, tie.base, limit, self.tolerance)?;
                if *n == 0 && subset == 0 { break; }
                counts.extra[subset] += *n;
            }
            if extra[0] > 0 { report.ties.push((i, extra)); }
        }
        Ok(())
    }
}

/// With a fixed cardinality and whole rate, only the cheapest size can
/// help a later inclusion. Never apply tolerance to a subtracted rate,
/// since the different rounding can exclude a feasible subset.
#[derive(Default)]
struct Packing {
    best: BTreeMap<(u64, u64), u64>,
    previous: Vec<((u64, u64), u64)>,
}

impl Packing {
    fn excess(&mut self, jobs: &[(u64, u64)], base: Resources, limit: Resources, tolerance: f64)
        -> Result<usize, Error>
    {
        // A base already over the ceiling ruled out every member alone.
        // It contributes no *additional* exclusions to the group.
        if jobs.is_empty() { return Ok(0); }
        let rate = limit.rate + tolerance;
        // Pure slot limits have a closed form. For joint constraints
        // preserve the scalar search limit even on a slots-only edit.
        if jobs.iter().all(|&cost| cost == (0, 0)) {
            return Ok((base.slots + jobs.len() as u64).saturating_sub(limit.slots) as usize);
        }
        self.best.clear();
        self.best.insert((base.slots, base.rate as u64), base.size);
        for &(dr, ds) in jobs {
            self.previous.clear();
            self.previous.extend(self.best.iter().map(|(&k, &v)| (k, v)));
            for &((n, r), s) in &self.previous {
                if n < limit.slots && (r + dr) as f64 <= rate && s + ds <= limit.size {
                    let cost = self.best.entry((n + 1, r + dr)).or_insert(s + ds);
                    *cost = (*cost).min(s + ds);
                }
            }
            if self.best.len() > 50_000 { return Err(Error::TooManyStates); }
        }
        let (&(n, _), _) = self.best.last_key_value().unwrap();
        Ok(jobs.len() - (n - base.slots) as usize)
    }
}
