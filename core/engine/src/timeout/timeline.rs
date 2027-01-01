//! Replay against an explicit clock. Sample identity includes the poll
//! position. An unmeasured poll and a measurement with no CPU value differ.
use super::{Input, Invalid, State, StepProgress, Stop, Trace};
use crate::{At, Rule};
use std::collections::BTreeMap;

#[derive(Clone, Debug)]
pub struct Timeline {
    ceiling: f64,
    polls: Vec<f64>,
    readings: BTreeMap<usize, (Option<f64>, u64)>,
}

/// Positions count from zero. A missing measurement ends only this trial.
/// A complete comparison covers the recorded clock through the first
/// requested stop, or through the last poll if there was no such request.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Trial {
    Complete { samples: usize, stop: Option<(usize, Stop)> },
    Missing { samples: usize, poll: usize },
}

impl Timeline {
    /// Check all claimed samples against the complete common clock before
    /// indexing any of them for reuse. Only the first arm may end the clock.
    pub fn verify(
        polls: Vec<f64>, ceiling: f64, window: f64, arms: &[Trace],
    ) -> Result<(Self, Vec<State>), Invalid> {
        if arms.is_empty() {
            return Err(Invalid::BadLimits);
        }
        let mut readings = BTreeMap::new();
        let mut states = Vec::with_capacity(arms.len());
        for (i, arm) in arms.iter().enumerate() {
            let mut times = polls.iter().copied();
            let state = arm.replay_on(ceiling, window, &mut times, |index, cpu, bytes| {
                let row = (cpu, bytes);
                if readings.insert(index, row).is_some_and(|prior| prior != row) {
                    return Err(Invalid::ConflictingSample);
                }
                Ok(())
            })?;
            if i == 0 && times.len() != 0 {
                return Err(Invalid::AfterStop);
            }
            states.push(state);
        }
        Ok((Self { polls, ceiling, readings }, states))
    }

    pub fn polls(&self) -> &[f64] {
        &self.polls
    }

    /// Jump between requests on a validated nondecreasing clock. A skipped
    /// poll changes only last_poll, overwritten before the next decision.
    /// Keep subtraction in the rule's order at binary64 boundaries.
    pub fn replay(&self, threshold: f64, window: f64) -> Result<Trial, Invalid> {
        let rule = StepProgress::new(threshold, self.ceiling, window)?;
        let mut state = State::default();
        let mut effects = Vec::new();
        let mut samples = 0;
        let mut start = 0;
        while start < self.polls.len() {
            let index = start + self.polls[start..].partition_point(|&t| {
                t <= self.ceiling && !rule.needs_sample(&state, t)
            });
            let Some(&elapsed) = self.polls.get(index) else { break };
            let offset = (index + samples) as u64;
            let at = At { offset, run: 0 };
            rule.transition(&mut state, at, &Input::Poll(elapsed), &mut effects)?;
            if let Some(request) = effects.pop() {
                let Some(&(cpu, bytes)) = self.readings.get(&index) else {
                    return Ok(Trial::Missing { samples, poll: index });
                };
                let input = Input::Sample { requested_at: request.requested_at, cpu, bytes };
                rule.transition(&mut state, At { offset: offset + 1, run: 0 }, &input, &mut effects)?;
                samples += 1;
            }
            if let Some(stop) = state.stopped {
                return Ok(Trial::Complete { samples, stop: Some((index, stop)) });
            }
            start = index + 1;
        }
        Ok(Trial::Complete { samples, stop: None })
    }
}
