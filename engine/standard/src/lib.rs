//! Stable observations, separate from providers and the views built from them.
#![forbid(unsafe_code)]

mod model;
mod view;
pub mod workflow;

pub use model::{Agent, Client, Fact, Id, Oid, Outcome, Record, Source};
pub use view::{apply, Claim, Decision, Index, Invocation, Present, View};

use itl_engine::{journal::{History, Identity}, At, Owner, ReplayError, Rule};
use serde::Serialize;

/// Persist observations once. No derived index, plugin configuration or
/// executable name is needed to check a frame. Rebuild views independently.
#[derive(Clone, Copy, Serialize)]
pub struct Archive;

impl Archive {
    pub fn identity(stream: &str) -> Identity<'_> {
        Identity { stream, revision: "itl-observations/v1", slots: 1 }
    }
}

impl Rule for Archive {
    type Input = Record;
    type State = ();
    type Decision = ();
    type Effect = ();

    fn transition(&self, _: &mut (), _: At, _: &Record, _: &mut Vec<()>) {}

    fn read_input(json: &[u8]) -> Option<(Record, usize)> { Record::read(json) }
}

/// Fold an independently verified stream into any downstream rule. No effects
/// escape, even for rules that would request work during live processing.
pub fn project<R: Rule<Input = Record>>(history: &History<Archive>, rule: R) -> Result<Owner<R>, ReplayError> {
    let mut owner = Owner::new(rule, 1);
    for (events, _) in history.groups() {
        owner.replay(owner.next_offset(), events, |_, _, _| {})?;
    }
    Ok(owner)
}
