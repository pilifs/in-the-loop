//! An ordered registration of independent attempts. An attempt makes one
//! request at a time and can depend on earlier replies. The adapter binds
//! the context and exact arguments into each request and authenticates the
//! evidence. A failure closes just the current attempt.
use crate::{At, Rule};
use serde::{Deserialize, Serialize};

pub type Digest = [u8; 32];

/// Configure the rule from the checked registration. Attempts and rounds
/// are one-based. A report, when required, follows all successful rounds.
#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
pub struct Plan {
    pub attempts: u32,
    pub rounds: u32,
    pub report: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Request {
    pub attempt: u32,
    pub round: u32,
    pub subject: Digest,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Input {
    Start(Request),
    /// A returned observation cites its request. None means a recorded
    /// failure. Missing evidence is the absence of this event altogether.
    Finish(Option<Digest>),
    Report(u32),
}

/// The next obligation, including the exact commitment of an open call.
/// Complete says nothing about whether the attempts succeeded or matched.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum State {
    Ready { attempt: u32, round: u32 },
    Pending(Request),
    Confirm { attempt: u32 },
    Complete,
}

impl Default for State {
    fn default() -> Self {
        Self::Ready { attempt: 1, round: 1 }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Error {
    InvalidPosition,
    Order,
    WrongSubject,
    AlreadyComplete,
}

impl Plan {
    fn after(&self, attempt: u32) -> State {
        if attempt == self.attempts {
            State::Complete
        } else {
            State::Ready { attempt: attempt + 1, round: 1 }
        }
    }

    /// Check the next event without consuming the previous position on
    /// refusal. A caller advancing a saved position must trust its origin.
    pub fn advance(&self, state: State, input: Input) -> Result<State, Error> {
        use State::*;
        let valid = |attempt, round| {
            (1..=self.attempts).contains(&attempt) && (1..=self.rounds).contains(&round)
        };
        let in_range = match state {
            Ready { attempt, round } | Pending(Request { attempt, round, .. }) => valid(attempt, round),
            Confirm { attempt } => self.report && valid(attempt, 1),
            Complete => valid(1, 1),
        };
        if !in_range {
            return Err(Error::InvalidPosition);
        }
        match (state, input) {
            (Ready { attempt, round }, Input::Start(r)) if (r.attempt, r.round) == (attempt, round) => Ok(Pending(r)),
            (Pending(r), Input::Finish(None)) => Ok(self.after(r.attempt)),
            (Pending(r), Input::Finish(Some(subject))) => {
                if subject != r.subject {
                    Err(Error::WrongSubject)
                } else if r.round < self.rounds {
                    Ok(Ready { attempt: r.attempt, round: r.round + 1 })
                } else if self.report {
                    Ok(Confirm { attempt: r.attempt })
                } else {
                    Ok(self.after(r.attempt))
                }
            }
            (Confirm { attempt }, Input::Report(n)) if n == attempt => Ok(self.after(n)),
            (Complete, _) => Err(Error::AlreadyComplete),
            _ => Err(Error::Order),
        }
    }
}

impl Rule for Plan {
    type State = State;
    type Input = Input;
    type Decision = Result<State, Error>;
    type Effect = Request;

    fn transition(&self, state: &mut State, _: At, input: &Input, out: &mut Vec<Request>) -> Self::Decision {
        let next = self.advance(*state, *input)?;
        if let State::Pending(request) = next {
            out.push(request);
        }
        *state = next;
        Ok(next)
    }
}

impl crate::journal::SingleFlight for Plan {
    fn settles(input: &Input, decision: &Self::Decision) -> bool {
        matches!(input, Input::Finish(_)) && decision.is_ok()
    }
}
