//! A downstream view over the same private history. Keep the standard
//! deduplication and causal checks, replace the question being answered.
use itl_engine::{At, Rule};
use itl_local::{Result, Store};
use itl_standard::{project, Decision, Fact, Index, Outcome, Record, View};
use std::collections::BTreeSet;

struct Failures;

impl Rule for Failures {
    type Input = Record;
    type State = (View, BTreeSet<itl_standard::Id>);
    type Decision = Decision;
    type Effect = ();

    fn transition(&self, (view, failed): &mut Self::State, at: At, row: &Record, out: &mut Vec<()>) -> Decision {
        let decision = Index.transition(view, at, row, out);
        if decision == Decision::Applied {
            if let Fact::Finished { invocation, outcome } = &row.fact {
                if *outcome != Outcome::Exit(0) { failed.insert(*invocation); }
            }
        }
        decision
    }
}

fn main() -> Result<()> {
    let folder = std::env::args_os().nth(1).ok_or("supply the directory printed by itl path")?;
    let history = Store::offline(folder.into())?.history()?;
    let owner = project(&history, Failures)?;
    let (view, failures) = owner.state(0).unwrap();
    println!("{} failed invocations, {} evidence issues", failures.len(), view.issues().len());
    Ok(())
}
