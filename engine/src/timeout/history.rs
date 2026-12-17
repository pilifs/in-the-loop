//! Replay compressed observation streams with the ordinary poll transition.
//! The first arm is authoritative. Other arms observed that same clock until
//! they stopped. None may supply a reading from after the first arm ended.
use super::{Input, Invalid, State, StepProgress};
use crate::{At, Rule};
use serde::Deserialize;

#[derive(Debug, Clone, Copy, Deserialize)]
pub struct Reading(pub f64, pub Option<f64>, pub u64);

#[derive(Debug, Clone, Deserialize)]
pub struct Trace {
    pub timeout: f64,
    pub samples: Vec<Reading>,
    pub last: Option<f64>,
}

impl Trace {
    /// Rebuild a completed stream from its requested measurements and final
    /// poll. Omitted intermediate polls cannot change the recorded decision.
    pub fn replay(&self, ceiling: f64, window: f64) -> Result<State, Invalid> {
        let final_poll = self.last.filter(|&last| self.samples.last().is_none_or(|r| last != r.0));
        self.check(ceiling, window, self.samples.iter().map(|r| r.0).chain(final_poll))
    }

    fn check(
        &self, ceiling: f64, window: f64, polls: impl Iterator<Item = f64>,
    ) -> Result<State, Invalid> {
        self.replay_on(ceiling, window, polls, |_, _, _| Ok(()))
    }

    pub(super) fn replay_on(
        &self, ceiling: f64, window: f64, polls: impl Iterator<Item = f64>,
        mut record: impl FnMut(usize, Option<f64>, u64) -> Result<(), Invalid>,
    ) -> Result<State, Invalid> {
        let rule = StepProgress::new(self.timeout, ceiling, window)?;
        let mut state = State::default();
        let mut effects = Vec::with_capacity(1);
        let mut samples = self.samples.iter();
        let mut at = At { offset: 0, run: 0 };
        for (index, elapsed) in polls.enumerate() {
            rule.transition(&mut state, at, &Input::Poll(elapsed), &mut effects)?;
            at.offset += 1;
            if let Some(request) = effects.pop() {
                let &Reading(when, cpu, bytes) = samples.next().ok_or(Invalid::MissingSample)?;
                if when != elapsed {
                    return Err(Invalid::UnexpectedSample);
                }
                let input = Input::Sample { requested_at: request.requested_at, cpu, bytes };
                rule.transition(&mut state, at, &input, &mut effects)?;
                record(index, cpu, bytes)?;
                at.offset += 1;
            }
            if state.stopped.is_some() {
                break;
            }
        }
        state.finish()?;
        if samples.next().is_some() {
            return Err(Invalid::UnexpectedSample);
        }
        if state.last_poll != self.last {
            return Err(Invalid::BadTime);
        }
        Ok(state)
    }
}

/// A sample request on either arm proves a poll on every running arm.
/// Replaying each trace in isolation misses both omitted polls and two
/// answers to the same request. An unavailable CPU reading is still evidence.
pub fn shared(traces: &[Trace], ceiling: f64, window: f64) -> Result<Vec<State>, Invalid> {
    let first = traces.first().ok_or(Invalid::BadLimits)?;
    if traces.len() == 1 {
        return Ok(vec![first.replay(ceiling, window)?]);
    }
    let mut readings = Vec::new();
    let mut times = Vec::new();
    for trace in traces {
        if trace.last > first.last {
            return Err(Invalid::BadTime);
        }
        if let Some(last) = trace.last {
            times.push(last);
        }
        for &reading in &trace.samples {
            if Some(reading.0) > trace.last {
                return Err(Invalid::BadTime);
            }
            times.push(reading.0);
            readings.push(reading);
        }
    }
    readings.sort_unstable_by(|a, b| a.0.total_cmp(&b.0));
    for pair in readings.windows(2) {
        let (a, b) = (pair[0], pair[1]);
        if a.0 == b.0 && (a.1 != b.1 || a.2 != b.2) {
            return Err(Invalid::ConflictingSample);
        }
    }
    times.sort_unstable_by(f64::total_cmp);
    times.dedup();
    traces.iter().map(|t| t.check(ceiling, window, times.iter().copied())).collect()
}
