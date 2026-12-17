//! Decision rule from the factory's turn reader. The importer authenticates
//! receipts and computes request IDs. All sessions and runs that could share
//! context must route to one owner slot. IDs are dense in that namespace.
mod trace;
pub use trace::{trace, trace_edits, Trace};
mod watch;
pub use watch::{Observation, Watch};
mod forks;
pub use forks::Forks;
mod sweep;
pub use sweep::Summary;
mod survey;
pub use survey::survey;

use crate::{causal, At, Rule};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

pub type Digest = [u8; 32];

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Turn {
    pub session: u32,
    pub launch: Option<u32>,
    pub gap: bool,
    /// Full recorded request commitment, including signer and occurrence.
    pub before: Digest,
    /// Full commitment under the rules or prompt being reviewed.
    pub requested: Digest,
    pub reply: Option<Digest>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Outcome {
    Recorded(Digest),
    Fresh,
    Unknown,
    Dependent(u64),
}

#[derive(Clone, Copy, Serialize)]
pub struct Review;

impl Rule for Review {
    type State = BTreeMap<u32, u64>;
    type Input = Turn;
    type Decision = Outcome;
    type Effect = Digest;

    fn transition(
        &self,
        blocked: &mut Self::State,
        at: At,
        turn: &Turn,
        effects: &mut Vec<Digest>,
    ) -> Outcome {
        let keys = std::iter::once(turn.session).chain(turn.launch);
        causal::propagate(blocked, std::iter::empty(), keys, |prior| {
            let outcome = if let Some(cause) = prior {
                Outcome::Dependent(cause)
            } else if turn.gap {
                Outcome::Unknown
            } else if turn.requested != turn.before {
                effects.push(turn.requested);
                Outcome::Fresh
            } else if let Some(reply) = turn.reply {
                return (Outcome::Recorded(reply), None);
            } else {
                Outcome::Unknown
            };
            (outcome, Some(prior.unwrap_or(at.offset)))
        })
    }
}
