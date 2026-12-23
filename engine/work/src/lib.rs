//! Work that every checkout of a repository shares. An event can be handed to
//! consumers, who claim it, finish it or give it back. A command is an event
//! that expects an answer.
//!
//! Callers send a [Request]. [Draft::decide] checks it against the rows so far
//! and returns the [Entry] to record. [Draft::enter] applies a recorded entry.
//! Nothing here reads a file or a clock, so a history replays to the same rows.
#![forbid(unsafe_code)]

mod facts;
mod json;
mod model;
mod request;
mod rows;
mod rules;
mod view;

pub use json::Json;
pub use model::{FORMAT, Actor, Basis, Call, Change, Entry, Event, Input, Kind, Outcome, Plain, Role, Target, There, Who};
pub use request::{Answer, Ask, Check, Claim, Cover, Declare, Inputs, Issue, Put, Record, Release, Renew, Request, Retry, Settle};
pub use rows::{Draft, Memory, Row, Rows, State};
pub use rules::{Decision, Failed, Fault, Reason, Reply, Work};
pub use view::{Answered, Filter, Handed, Item, Names, Progress, Question, Shown, Told};

use itl_engine::{journal::{Identity, SingleFlight}, At, Rule};
use serde::Serialize;

/// Keep recorded entries as they are, each as its own text. The rows are
/// rebuilt from them, so a later version can index the same history
/// differently, and an earlier one can pass on fields it does not know.
#[derive(Clone, Copy, Serialize)]
pub struct Entries;

impl Entries {
    pub fn identity(stream: &str) -> Identity<'_> {
        Identity { stream, revision: "itl-work/v2", slots: 1 }
    }
}

impl Rule for Entries {
    type Input = Json;
    type State = ();
    type Decision = ();
    type Effect = ();

    fn transition(&self, _: &mut (), _: At, _: &Json, _: &mut Vec<()>) {}
}

impl SingleFlight for Entries {
    fn settles(_: &Json, _: &()) -> bool { false }
}
