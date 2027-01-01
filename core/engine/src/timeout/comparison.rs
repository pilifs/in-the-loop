//! Compile the range of alternative thresholds supported by a pair of
//! compressed observation streams. No live sampler is available to a review.
use super::{shared, Invalid, Reading, State, Stop, Timeline, Trace, Trial};
use serde::{Deserialize, Serialize};

/// A complete journal and the decision claimed by its producer.
#[derive(Debug, Clone, Deserialize)]
pub struct Arm {
    pub samples: Vec<Reading>,
    pub last: Option<f64>,
    pub stopped: Option<Stop>,
    pub overran: bool,
}

/// The first arm owns the clock. A missing or cut short arm provides no
/// measurements. Keep an incomplete preview distinct from no preview.
#[derive(Debug, Clone, Default, Deserialize)]
pub struct Evidence {
    pub window: Option<f64>,
    pub live: Option<Arm>,
    pub preview: Option<(f64, Option<Arm>)>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Gap {
    LaterThreshold,
    NoWindow,
    NoClock,
    Incomplete,
    EarlierPoll,
    SkippedSample,
    NoPreview,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Change {
    Same,
    Stop,
    Later,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Decision {
    NoPoll,
    TooShort,
    /// The Boolean records reuse across a different preview threshold.
    Matched(Change, bool),
    /// Replayed requests against a complete clock. Positions are zero-based.
    Measured { change: Change, samples: usize, stop: Option<usize> },
    Missing { samples: usize, poll: usize },
    Open(Gap),
    /// Position of the earliest changed stage needing new work.
    Blocked(usize),
}

#[derive(Clone, Copy, Debug)]
enum Clock {
    Unknown,
    Empty,
    Until(f64),
}

#[derive(Clone, Debug)]
enum Coverage {
    Absent,
    Incomplete,
    Interval { lower: f64, first: Option<f64>, decision: Change },
    Exact { clock: Box<Timeline>, live: Option<Stop> },
}

/// Only a complete clock retains measurements indexed by poll position.
#[derive(Clone, Debug)]
pub struct Step {
    before: f64,
    window: Option<f64>,
    clock: Clock,
    coverage: Coverage,
}

fn valid(n: f64) -> bool {
    n.is_finite() && n >= 0.
}

impl Arm {
    fn split(self, timeout: f64) -> (Trace, (Option<Stop>, bool)) {
        (Trace { timeout, samples: self.samples, last: self.last }, (self.stopped, self.overran))
    }
}

fn check(state: &State, expected: (Option<Stop>, bool)) -> Result<(), Invalid> {
    if (state.stopped, state.overran) != expected {
        return Err(Invalid::DecisionMismatch);
    }
    Ok(())
}

impl Evidence {
    /// All clocks are in seconds. Tolerance accounts for rounding in the
    /// elapsed time, never in a measured poll or the hard ceiling.
    pub fn prepare(
        self, before: f64, ceiling: f64, elapsed: Option<f64>, tolerance: f64,
    ) -> Result<Step, Invalid> {
        self.prepare_on(before, ceiling, elapsed, tolerance, None)
    }

    /// A supplied clock must contain every live poll in order, including
    /// those after the preview stopped. Never infer it from sample times.
    pub fn prepare_on(
        self, before: f64, ceiling: f64, elapsed: Option<f64>, tolerance: f64,
        polls: Option<Vec<f64>>,
    ) -> Result<Step, Invalid> {
        let Self { window, live, preview } = self;
        if !valid(before) || !valid(ceiling) || !valid(tolerance)
            || !elapsed.is_none_or(valid) || !window.is_none_or(valid)
            || preview.as_ref().is_some_and(|(t, _)| !valid(*t) || *t >= before)
        {
            return Err(Invalid::BadLimits);
        }
        let bound = elapsed.map(|t| t + tolerance);
        let until = |t: f64| Clock::Until(t.min(ceiling));
        let clock = match &live {
            Some(arm) => match arm.last {
                Some(last) if bound.is_some_and(|t| last > t) => return Err(Invalid::BadTime),
                Some(last) => until(last),
                None => Clock::Empty,
            },
            None => bound.map_or(Clock::Unknown, until),
        };
        let coverage = if let Some(polls) = polls {
            let window = window.ok_or(Invalid::BadLimits)?;
            let (a, expected) = live.ok_or(Invalid::MissingSample)?.split(before);
            let mut arms = vec![a];
            let mut claims = vec![expected];
            if let Some((lower, shadow)) = preview {
                let (b, claimed) = shadow.ok_or(Invalid::MissingSample)?.split(lower);
                arms.push(b);
                claims.push(claimed);
            }
            let (timeline, states) = Timeline::verify(polls, ceiling, window, &arms)?;
            for (state, claim) in states.iter().zip(claims) {
                check(state, claim)?;
            }
            Coverage::Exact { clock: Box::new(timeline), live: expected.0 }
        } else if let Some((lower, Some(shadow))) = preview {
            let window = window.ok_or(Invalid::BadLimits)?;
            let (a, expected_a) = live.ok_or(Invalid::MissingSample)?.split(before);
            let (b, expected_b) = shadow.split(lower);
            let first = b.samples.first().map(|r| r.0);
            let states = shared(&[a, b], ceiling, window)?;
            let (a, b) = (&states[0], &states[1]);
            check(a, expected_a)?;
            check(b, expected_b)?;
            let decision = if b.stopped.is_some() {
                if b.stopped == a.stopped && b.last_poll == a.last_poll {
                    Change::Same
                } else {
                    Change::Stop
                }
            } else if a.stopped.is_some() {
                Change::Later
            } else {
                Change::Same
            };
            Coverage::Interval { lower, first, decision }
        } else {
            if let Some(arm) = live {
                let (trace, expected) = arm.split(before);
                check(&trace.replay(ceiling, window.ok_or(Invalid::BadLimits)?)?, expected)?;
            }
            if preview.is_some() { Coverage::Incomplete } else { Coverage::Absent }
        };
        Ok(Step { before, window, clock, coverage })
    }
}

impl Step {
    /// The last possible sampling time and the required interval. A
    /// complete clock with no polls differs from a missing clock.
    pub fn horizon(&self) -> (Option<f64>, Option<f64>) {
        let end = match self.clock {
            Clock::Unknown => None,
            Clock::Empty => Some(0.0),
            Clock::Until(t) => Some(t),
        };
        (end, self.window)
    }

    fn evaluate(&self, after: f64) -> Result<Decision, Invalid> {
        let Coverage::Exact { clock, live } = &self.coverage else {
            return Ok(self.classify(after));
        };
        match clock.replay(after, self.window.ok_or(Invalid::BadLimits)?)? {
            Trial::Missing { samples, poll } => Ok(Decision::Missing { samples, poll }),
            Trial::Complete { samples, stop } => {
                let change = match stop {
                    Some((i, reason)) if i + 1 != clock.polls().len() || Some(reason) != *live => Change::Stop,
                    None if live.is_some() => Change::Later,
                    _ => Change::Same,
                };
                Ok(Decision::Measured { change, samples, stop: stop.map(|(i, _)| i) })
            }
        }
    }

    /// Every omitted poll before the first sample was at or below the
    /// preview threshold. Raising it strictly short of that sample preserves
    /// every request, by induction on the subsequent progress state.
    fn classify(&self, after: f64) -> Decision {
        if after > self.before {
            return Decision::Open(Gap::LaterThreshold);
        }
        let Some(window) = self.window else { return Decision::Open(Gap::NoWindow) };
        if let Coverage::Interval { lower, first, decision } = self.coverage {
            if lower <= after && first.is_none_or(|t| after < t) {
                return Decision::Matched(decision, after != lower);
            }
        }
        match self.clock {
            Clock::Unknown => return Decision::Open(Gap::NoClock),
            Clock::Empty => return Decision::NoPoll,
            Clock::Until(end) if end <= after || end - after < window => return Decision::TooShort,
            Clock::Until(_) => {}
        }
        Decision::Open(match self.coverage {
            Coverage::Absent => Gap::NoPreview,
            Coverage::Incomplete => Gap::Incomplete,
            Coverage::Interval { lower, .. } if after < lower => Gap::EarlierPoll,
            Coverage::Interval { .. } => Gap::SkippedSample,
            Coverage::Exact { .. } => unreachable!("complete clock handled by evaluate"),
        })
    }
}

/// Start a fresh sequence for each independent history and each proposal.
/// Visit stages in order. An unchanged stage requires no comparison.
#[derive(Default)]
pub struct Sequence {
    blocker: Option<usize>,
}

impl Sequence {
    pub fn compare(
        &mut self, position: usize, step: &Step, after: f64,
    ) -> Result<Option<Decision>, Invalid> {
        if !valid(after) {
            return Err(Invalid::BadLimits);
        }
        if after == step.before {
            return Ok(None);
        }
        if let Some(earlier) = self.blocker {
            return Ok(Some(Decision::Blocked(earlier)));
        }
        let outcome = step.evaluate(after)?;
        if matches!(outcome, Decision::Open(_) | Decision::Missing { .. }
            | Decision::Matched(Change::Stop | Change::Later, _)
            | Decision::Measured { change: Change::Stop | Change::Later, .. }) {
            self.blocker = Some(position);
        }
        Ok(Some(outcome))
    }
}

/// Aggregate independent sequences in occurrence order. A result at one
/// position can block its own suffix but never another occurrence.
#[derive(Default, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Summary {
    pub changed_steps: usize,
    pub short: usize,
    pub same: usize,
    pub open: usize,
    pub stop: usize,
    pub later: usize,
    pub blocked: usize,
    pub matched: usize,
    pub equivalent: usize,
    pub first_open: Option<u32>,
    pub first_stop: Option<u32>,
}

impl Summary {
    pub fn observe(&mut self, row: u32, decision: Decision) {
        self.changed_steps += 1;
        match decision {
            Decision::Matched(change, _) | Decision::Measured { change, .. } => {
                self.matched += 1;
                self.equivalent += usize::from(matches!(decision, Decision::Matched(_, true)));
                match change {
                    Change::Same => self.same += 1,
                    Change::Later => self.later += 1,
                    Change::Stop => {
                        self.stop += 1;
                        self.first_stop.get_or_insert(row);
                    }
                }
            }
            Decision::Open(_) | Decision::Missing { .. } => {
                self.open += 1;
                self.first_open.get_or_insert(row);
            }
            Decision::Blocked(_) => self.blocked += 1,
            Decision::NoPoll | Decision::TooShort => self.short += 1,
        }
    }
}
