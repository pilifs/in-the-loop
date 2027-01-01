//! A monotone sweep over a fixed floor, cap and set of protected groups.
//! Find each restoration once rather than scanning every row at every tick.
use super::{Error, Index, Policy};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// Inclusive positive multipliers in units of 1 / scale. The final
/// multiplier must reproduce the original budget policy exactly.
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Grid {
    pub first: u32,
    pub last: u32,
    pub scale: u32,
}

impl Grid {
    fn multiplier(self, tick: u32) -> f64 {
        f64::from(tick) / f64::from(self.scale)
    }

    // The predicate holds at first with high excluded. Test real grid
    // values, including ties, without inverting floating-point arithmetic.
    fn boundary(self, mut high: u32, holds: impl Fn(u32) -> bool) -> u32 {
        let mut low = self.first;
        while high - low > 1 {
            let mid = low + (high - low) / 2;
            if holds(mid) {
                low = mid;
            } else {
                high = mid;
            }
        }
        high
    }
}

/// A newly crossed elapsed time or enough remaining time for a full
/// interval. Neither implies that a worker would have stopped.
#[derive(Clone, Copy, Debug)]
pub enum Criterion {
    Crossing,
    Room { end: Option<f64>, duration: Option<f64> },
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Event {
    pub tick: u32,
    pub open: usize,
    pub changed_steps: usize,
}

/// The inclusive lower bound excludes all passes. The inclusive upper
/// bound retains every requested target exposed at the first tick. A
/// lower bound above the upper bound means no choice meets both goals.
#[derive(Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Window {
    pub lower: u32,
    pub upper: u32,
    pub targets: usize,
    pub missing_clocks: usize,
    pub missing_windows: usize,
    /// Original occurrence and its (stage, last exposed tick) pairs.
    pub hits: Vec<(u32, Vec<(usize, u32)>)>,
    /// At the first tick and every change in request or stage counts.
    pub events: Vec<Event>,
}

impl Index {
    /// Examine the audited requests only. A target without a hit at the
    /// first tick contributes no constraint. Missing measurements on
    /// changed stages count separately. The caller retains baseline gaps.
    pub fn window(
        &self, grid: Grid, protect: u64, targets: &[u32],
        mut criterion: impl FnMut(u32, usize) -> Criterion,
    ) -> Result<Window, Error> {
        let original = self.original.budget;
        if grid.scale == 0 || grid.first == 0 || grid.first > grid.last
            || grid.multiplier(grid.last) != original.multiplier
        {
            return Err(Error::Terms);
        }
        let mut retain = vec![false; self.rows.len()];
        for &id in targets {
            let i = id as usize;
            if i >= retain.len() || self.rows[i].passed || std::mem::replace(&mut retain[i], true) {
                return Err(Error::Position(id));
            }
        }
        let mut out = Window {
            lower: grid.first, upper: grid.last, targets: 0, missing_clocks: 0,
            missing_windows: 0, hits: Vec::new(), events: Vec::new(),
        };
        let mut counts = Event { tick: grid.first, open: 0, changed_steps: 0 };
        let mut restored = BTreeMap::<u32, (usize, usize)>::new();
        for (i, row) in self.rows.iter().enumerate() {
            let Some(req) = &row.request else { continue };
            if protect & (1 << row.group) != 0 || req.explicit.is_some() {
                continue;
            }
            let limit = |tick| req.limit(Policy { multiplier: grid.multiplier(tick), ..original });
            let start = limit(grid.first);
            if start >= req.before {
                continue;
            }
            let closes = grid.boundary(grid.last, |tick| limit(tick) < req.before);
            counts.open += 1;
            restored.entry(closes).or_default().0 += 1;
            let mut hits = Vec::new();
            let mut until = None;
            for (stage, part) in req.stages.iter().enumerate() {
                let (after, _, crossed) = part.compare(start);
                if after >= part.before {
                    continue;
                }
                counts.changed_steps += 1;
                // While changed, the stage follows the request. Any
                // explicit lesser cap is already reflected in before.
                let same = if part.before == req.before {
                    closes
                } else {
                    grid.boundary(closes, |tick| limit(tick) < part.before)
                };
                restored.entry(same).or_default().1 += 1;
                let excluded = match criterion(i as u32, stage) {
                    Criterion::Crossing if !crossed => continue,
                    Criterion::Crossing => {
                        let elapsed = part.elapsed.ok_or(Error::Baseline(i))?;
                        grid.boundary(same, |tick| limit(tick) < elapsed)
                    }
                    Criterion::Room { end, duration } => {
                        let valid = |n: f64| n.is_finite() && n >= 0.;
                        if !end.is_none_or(valid) || !duration.is_none_or(valid) || end.is_some_and(|v| v > req.ceiling) {
                            return Err(Error::Baseline(i));
                        }
                        out.missing_clocks += usize::from(end.is_none());
                        out.missing_windows += usize::from(duration.is_none());
                        let (Some(end), Some(duration)) = (end, duration) else { continue };
                        let room = |value| end > value && end - value >= duration;
                        if !room(after) {
                            continue;
                        }
                        grid.boundary(same, |tick| room(limit(tick)))
                    }
                };
                hits.push((stage, excluded - 1));
                until = Some(until.unwrap_or(0).max(excluded - 1));
            }
            if let Some(last) = until {
                if row.passed {
                    out.lower = out.lower.max(last + 1);
                } else if retain[i] {
                    out.upper = out.upper.min(last);
                    out.targets += 1;
                }
                out.hits.push((i as u32, hits));
            }
        }
        out.events.push(counts);
        for (tick, (jobs, steps)) in restored {
            counts.tick = tick;
            counts.open -= jobs;
            counts.changed_steps -= steps;
            out.events.push(counts);
        }
        Ok(out)
    }
}
