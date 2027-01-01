//! Shadow the runner's `jobs/timeout_policy.py` StepProgress policy.
//!
//! A run here is one step. The Python callback becomes a sample request
//! followed by a separate observation. The adapter must bind the observation
//! to the same history, run and polling offset. A stop is a decision for the
//! runner, never a signal sent by the rule.

use crate::{At, Rule};
use serde::{Deserialize, Serialize};

mod history;
mod timeline;
pub mod comparison;
pub use history::{shared, Reading, Trace};
pub use timeline::{Timeline, Trial};

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum Input {
    /// Monotonic elapsed seconds since the step began.
    Poll(f64),
    Sample {
        requested_at: u64,
        /// Cumulative CPU seconds. An unavailable reading is still a sample.
        cpu: Option<f64>,
        bytes: u64,
    },
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct SampleRequest {
    pub requested_at: u64,
    pub elapsed: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Stop {
    Ceiling,
    Stalled,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Invalid {
    DecisionMismatch,
    ConflictingSample,
    BadLimits,
    BadTime,
    BadCpu,
    MissingSample,
    UnexpectedSample,
    AfterStop,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct State {
    pub last_poll: Option<f64>,
    pub overran: bool,
    pub checked: f64,
    /// CPU seconds, log bytes and elapsed seconds at the last sign of progress.
    pub progress: Option<(f64, u64, f64)>,
    pub pending: Option<u64>,
    pub stopped: Option<Stop>,
}

impl State {
    /// Check a declared complete history. A batch can end mid-request.
    pub fn finish(&self) -> Result<(), Invalid> {
        if self.pending.is_some() {
            return Err(Invalid::MissingSample);
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct StepProgress {
    timeout: f64,
    ceiling: Option<f64>,
    stall_window: f64,
}

impl StepProgress {
    fn needs_sample(&self, state: &State, elapsed: f64) -> bool {
        elapsed > self.timeout && (state.progress.is_none()
            || elapsed - state.checked >= self.stall_window.min(30.0))
    }

    /// Limits in seconds. The runner allows an unbounded ceiling.
    pub fn new(timeout: f64, ceiling: f64, stall_window: f64) -> Result<Self, Invalid> {
        if !timeout.is_finite()
            || timeout < 0.0
            || ceiling.is_nan()
            || ceiling < 0.0
            || !stall_window.is_finite()
            || stall_window < 0.0
        {
            return Err(Invalid::BadLimits);
        }
        Ok(Self {
            timeout,
            ceiling: ceiling.is_finite().then_some(ceiling),
            stall_window,
        })
    }
}

impl Rule for StepProgress {
    type Input = Input;
    type State = State;
    type Effect = SampleRequest;
    type Decision = Result<Option<Stop>, Invalid>;

    fn transition(
        &self,
        state: &mut State,
        at: At,
        input: &Input,
        effects: &mut Vec<SampleRequest>,
    ) -> Self::Decision {
        if state.stopped.is_some() {
            return Err(Invalid::AfterStop);
        }
        match *input {
            Input::Poll(elapsed) => {
                state.finish()?;
                if !elapsed.is_finite() || elapsed < state.last_poll.unwrap_or(0.0) {
                    return Err(Invalid::BadTime);
                }
                state.last_poll = Some(elapsed);
                if self.ceiling.is_some_and(|limit| elapsed > limit) {
                    state.stopped = Some(Stop::Ceiling);
                } else if elapsed > self.timeout {
                    state.overran = true;
                    if self.needs_sample(state, elapsed) {
                        state.checked = elapsed;
                        state.pending = Some(at.offset);
                        effects.push(SampleRequest {
                            requested_at: at.offset,
                            elapsed,
                        });
                    }
                }
            }
            Input::Sample {
                requested_at,
                cpu,
                bytes,
            } => {
                if state.pending != Some(requested_at) {
                    return Err(Invalid::UnexpectedSample);
                }
                if cpu.is_some_and(|c| !c.is_finite() || c < 0.0) {
                    return Err(Invalid::BadCpu);
                }
                state.pending = None;
                let elapsed = state.checked;
                if let (Some((previous, size, when)), Some(now)) = (state.progress, cpu) {
                    // Match Python's binary64 comparison, including equality at 1%.
                    if bytes == size && now - previous <= 0.01 * (elapsed - when) {
                        if elapsed - when >= self.stall_window {
                            state.stopped = Some(Stop::Stalled);
                        }
                        return Ok(state.stopped);
                    }
                }
                state.progress = Some((cpu.unwrap_or(0.0), bytes, elapsed));
            }
        }
        Ok(state.stopped)
    }
}

impl crate::journal::SingleFlight for StepProgress {
    fn settles(input: &Input, decision: &Self::Decision) -> bool {
        matches!(input, Input::Sample { .. }) && decision.is_ok()
    }
}
