//! Validate a projected response stream in order. Only content commitments
//! enter the rule. A transport success alone cannot establish completion.
mod recorder;
pub use recorder::{Error as CaptureError, Recorder};

use crate::{At, Rule};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

pub type Commitment = [u8; 32];

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Signal {
    Bind(Commitment),
    Start,
    Message(Commitment),
    Activity,
    Begin(Commitment),
    End(Commitment),
    Complete,
    Failed,
    Error,
    Invalid,
    Close { success: bool, answer: Option<Commitment> },
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
enum Phase {
    #[default]
    Waiting,
    Bound,
    Running,
    Ended,
    Closed,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Interruption {
    Failed,
    Invalid,
    Error,
    WrongThread,
    Order,
    Duplicate,
    Unmatched,
    Incomplete,
    Outstanding,
    Exit,
    MissingAnswer,
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct State {
    phase: Phase,
    thread: Option<Commitment>,
    last: Option<Commitment>,
    active: BTreeSet<Commitment>,
    done: BTreeSet<Commitment>,
    tools: u64,
    first: Option<Interruption>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Decision {
    Pending,
    Closed {
        thread: Option<Commitment>,
        tools: u64,
        interruption: Option<Interruption>,
        reply: Option<Commitment>,
    },
    AfterClose,
}

#[derive(Clone, Copy, Serialize)]
pub struct Stream {
    pub resume: Option<Commitment>,
}

impl Rule for Stream {
    type State = State;
    type Input = Signal;
    type Decision = Decision;
    type Effect = ();

    fn transition(&self, state: &mut State, _: At, input: &Signal, _: &mut Vec<()>) -> Decision {
        use Interruption as Why;
        use Signal::*;
        if state.phase == Phase::Closed {
            return Decision::AfterClose;
        }
        let issue = match *input {
            Close { success, answer } => {
                let missing = if state.phase != Phase::Ended {
                    Some(Why::Incomplete)
                } else if !state.active.is_empty() {
                    Some(Why::Outstanding)
                } else if !success {
                    Some(Why::Exit)
                } else if answer.is_none() || state.last != answer {
                    Some(Why::MissingAnswer)
                } else {
                    None
                };
                state.phase = Phase::Closed;
                state.first = state.first.or(missing);
                return Decision::Closed {
                    thread: state.thread,
                    tools: state.tools,
                    interruption: state.first,
                    reply: answer.filter(|_| state.first.is_none()),
                };
            }
            Failed => Some(Why::Failed),
            Invalid => Some(Why::Invalid),
            Error => Some(Why::Error),
            Bind(thread) if state.phase == Phase::Waiting => {
                state.phase = Phase::Bound;
                state.thread = Some(thread);
                self.resume.is_some_and(|id| id != thread).then_some(Why::WrongThread)
            }
            Start if state.phase == Phase::Bound => {
                state.phase = Phase::Running;
                None
            }
            Bind(_) | Start => Some(Why::Order),
            _ if state.phase != Phase::Running => Some(Why::Order),
            Message(id) => {
                state.last = Some(id);
                None
            }
            Activity => {
                state.last = None;
                None
            }
            Complete => {
                state.phase = Phase::Ended;
                None
            }
            Begin(id) => {
                state.last = None;
                state.tools += 1;
                (!state.active.insert(id) || state.done.contains(&id)).then_some(Why::Duplicate)
            }
            End(id) => {
                state.last = None;
                state.done.insert(id);
                (!state.active.remove(&id)).then_some(Why::Unmatched)
            }
        };
        state.first = state.first.or(issue);
        Decision::Pending
    }
}

/// A framing error makes the entire observation unusable. A well-formed
/// report of a failed or interrupted exchange instead has a decision.
#[derive(Debug, PartialEq, Eq)]
pub enum ReadError<E> {
    Input(E),
    TooLong,
    EarlyClose,
}

impl Stream {
    /// Replay an untrusted projection as it decodes. Keep only transition
    /// state, including the identities needed to detect duplicate requests.
    /// Consume the entire projection even after an interruption. Neither a
    /// prefix nor an embedded close can release a decision.
    pub fn read<E>(
        &self,
        signals: impl IntoIterator<Item = Result<Signal, E>>,
        limit: u64,
        success: bool,
        answer: Option<Commitment>,
    ) -> Result<(u64, Decision), ReadError<E>> {
        let mut state = State::default();
        let mut at = At { run: 0, offset: 0 };
        let mut effects = Vec::new();
        for input in signals {
            let signal = input.map_err(ReadError::Input)?;
            if at.offset == limit {
                return Err(ReadError::TooLong);
            }
            if matches!(signal, Signal::Close { .. }) {
                return Err(ReadError::EarlyClose);
            }
            self.transition(&mut state, at, &signal, &mut effects);
            at.offset += 1;
        }
        let close = Signal::Close { success, answer };
        Ok((at.offset, self.transition(&mut state, at, &close, &mut effects)))
    }
}
