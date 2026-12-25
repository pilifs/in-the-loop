//! Git observations describe occurrences. Rewrite edges explain identity
//! changes only, never authorship or coverage on the new object.
mod writer;
pub(super) use writer::replacements;

use super::{hooks, window, Caller, Link};
use crate::events::observations::Observation;
use itl_local::{Known, Lookup};
use itl_standard::{Id, Oid};
use serde_json::{json, Value};
use std::path::Path;

pub(super) struct Seen {
    pub journal: String,
    pub id: Id,
    pub head: String,
    pub offset: u64,
    pub observation: Observation,
}

fn session(root: &Path, journal: &str, client: &str, id: Id) -> bool {
    Lookup::registered(root, journal).ok().flatten()
        .and_then(|store| store.session(id).ok().flatten())
        .and_then(|agent| hooks::conversation(id, agent))
        .is_some_and(|owner| owner.name == client)
}

pub(super) fn explain(root: &Path, commit: &Oid, object: Option<&mut Value>, origins: &mut Vec<Value>,
    predecessors: &mut Vec<Value>, records: Vec<Seen>, tools: bool,
    covered: impl Fn(&str, &str) -> bool) -> Vec<&'static str> {
    let mut gaps = vec![];
    let mut observations = vec![];
    for Seen { journal, id, head, offset, observation } in records {
        let mut row = json!({"journal":journal, "record":id, "offset":offset, "head":head});
        let action = match &observation {
            Observation::Amend { .. } => "amend",
            Observation::Rebase { .. } => "rebase",
            Observation::Commit { .. } => "commit",
        };
        match observation {
            Observation::Amend { before, .. } | Observation::Rebase { before, .. } => {
                row["basis"] = "post-rewrite".into();
                row["action"] = action.into();
                row["commit"] = json!(before);
                predecessors.push(row);
            }
            Observation::Commit { operation, tree, parents, caller, .. } => {
                // A pruned target still has its journaled rewrite edges.
                // Only attribute a maker against the actual Git object.
                let Some(object) = object.as_deref() else { continue; };
                if object["tree"] != json!(tree) || object["parents"] != json!(parents) {
                    gaps.push("object-mismatch");
                    continue;
                }
                row["operation"] = json!(operation);
                observations.push(row.clone());
                let Ok(caller) = serde_json::from_value::<Caller>(caller) else {
                    gaps.push("invalid-caller");
                    continue;
                };
                if !caller.valid() { gaps.push("invalid-caller"); continue; }
                let mut turns = vec![];
                let mut calls = vec![];
                let extent = match &caller.link {
                    Link::ObservedCall(b) if covered(&b.journal, &b.head) && window::verified(root, b) => {
                        if let Some(turn) = b.turn {
                            turns.push(turn);
                            calls.push(json!({"id":b.call, "turn":turn, "launch":b.launch, "offset":b.offset}));
                        }
                        "committing-call"
                    }
                    Link::ObservedSession { journal, head, client, session: id }
                        if covered(journal, head) && session(root, journal, client, *id) => "session",
                    Link::WorkerStart(p) if p.journal == journal && p.offset <= offset => "worker-command",
                    Link::Unavailable => { gaps.push("caller-not-on-record"); continue; }
                    _ => { gaps.push("unverified-caller"); continue; }
                };
                if caller.gap.is_some() { gaps.push("incomplete-caller"); }
                row["source"] = "git".into();
                row["extent"] = extent.into();
                row["turns"] = json!(turns);
                if tools { row["tools"] = json!(calls); }
                row["receipt"] = json!({"version":1,"candidate":commit,"operation":operation,
                    "tree":tree,"parents":parents,"caller":caller});
                origins.push(row);
            }
        }
    }
    if let Some(object) = object { object["observations"] = observations.into(); }
    gaps
}

#[cfg(feature = "jj")]
pub(super) fn evolution(root: &Path, commit: &Oid, rows: &mut Vec<Value>,
    gaps: &mut std::collections::BTreeSet<(&'static str, String, &'static str)>) {
    match itl_adapters::jj::predecessors(root, &commit.to_string()) {
        Ok(Some((operation, previous))) => for commit in previous {
            rows.push(json!({"basis":"jj-evolog","operation":operation,"commit":commit}));
        },
        Ok(None) => (),
        Err(_) => { gaps.insert(("rewrite", String::new(), "jj-evolution-unavailable")); }
    }
}
