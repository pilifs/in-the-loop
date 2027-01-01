//! The saved forms of a workflow and of a trial, written as they are read.
//!
//! Each was a tree of values, which prints the names of an object in order whatever order its
//! type declares them in. The types here declare them in that order, borrow from the projection
//! and go to the writer a step at a time: the bytes are the ones the tree printed, and the tree,
//! several times the size of what it prints, is never built.
use crate::Result;
use itl_engine::selection::Arrival;
use itl_standard::{workflow::{FreshStart, Pick, Step, Trial, Workflow}, Id, Outcome};
use serde::{Serialize, Serializer};
use std::{collections::BTreeMap, io::Write};

/// A value whose type declares its names in another order, through the tree that sorts them.
/// A workflow has few of these: its picks, and the starts of a fresh attempt.
struct Sorted<'a, T: ?Sized>(&'a T);

impl<T: Serialize + ?Sized> Serialize for Sorted<'_, T> {
    fn serialize<S: Serializer>(&self, serializer: S) -> std::result::Result<S::Ok, S::Error> {
        serde_json::to_value(self.0).map_err(serde::ser::Error::custom)?.serialize(serializer)
    }
}

#[derive(Serialize)]
struct Link {
    also_used: bool,
    previous: Id,
}

/// One step, with the names `Step` serializes and none of those it skips.
#[derive(Serialize)]
struct Row<'a> {
    context: &'a [Id],
    #[serde(skip_serializing_if = "Option::is_none")]
    conversation: Option<Link>,
    gap: bool,
    inputs: &'a [Id],
    invocation: Id,
    outcome: Option<Outcome>,
    output: Option<[u8; 32]>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pick: Option<Sorted<'a, Pick>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    request: Option<&'a str>,
    session: Option<Id>,
}

/// The steps, each made as it is written.
struct Rows<'a>(&'a [Step]);

impl Serialize for Rows<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> std::result::Result<S::Ok, S::Error> {
        serializer.collect_seq(self.0.iter().map(|step| Row {
            context: &step.context,
            conversation: step.conversation.map(|c| Link { also_used: c.also_used, previous: c.previous }),
            gap: step.gap, inputs: &step.inputs, invocation: step.invocation, outcome: step.outcome,
            output: step.output, pick: step.pick.as_ref().map(Sorted), request: step.request.as_deref(),
            session: step.session,
        }))
    }
}

#[derive(Serialize)]
struct Projection<'a> {
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    arrivals: &'a BTreeMap<Id, Arrival>,
    opaque: usize,
    revision: &'a str,
    steps: Rows<'a>,
}

impl<'a> Projection<'a> {
    fn of(w: &'a Workflow) -> Self {
        Self { arrivals: &w.arrivals, opaque: w.opaque, revision: &w.revision, steps: Rows(&w.steps) }
    }
}

#[derive(Serialize)]
struct Later<'a> {
    #[serde(skip_serializing_if = "<[Id]>::is_empty")]
    additional: &'a [Id],
    alternative: Id,
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    arrivals: &'a BTreeMap<Id, Arrival>,
    evidence: Rows<'a>,
    excluded_starts: usize,
    extra_opaque: usize,
    parent: Projection<'a>,
    revision: &'a str,
    updated: &'a [Id],
}

#[derive(Serialize)]
struct Saved<'a> {
    schema: &'a str,
    #[serde(skip_serializing_if = "Option::is_none")]
    starts: Option<Sorted<'a, [FreshStart]>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    trial: Option<Later<'a>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    workflow: Option<Projection<'a>>,
}

fn line(out: &mut dyn Write, saved: &Saved) -> Result<()> {
    serde_json::to_writer(&mut *out, saved)?;
    Ok(writeln!(out)?)
}

/// `{"schema":…,"workflow":…}` and a line end.
pub(super) fn workflow(out: &mut dyn Write, schema: &str, w: &Workflow) -> Result<()> {
    line(out, &Saved { schema, starts: None, trial: None, workflow: Some(Projection::of(w)) })
}

/// `{"schema":…,"trial":…}` and a line end, with the fresh starts between the two when there are any.
pub(super) fn trial(out: &mut dyn Write, schema: &str, t: &Trial, starts: Option<&[FreshStart]>) -> Result<()> {
    let later = Later {
        additional: &t.additional, alternative: t.alternative, arrivals: &t.arrivals, evidence: Rows(&t.evidence),
        excluded_starts: t.excluded_starts, extra_opaque: t.extra_opaque, parent: Projection::of(&t.parent),
        revision: &t.revision, updated: &t.updated,
    };
    line(out, &Saved { schema, starts: starts.map(Sorted), trial: Some(later), workflow: None })
}

#[cfg(test)]
mod tests {
    use super::*;
    use itl_engine::{journal::{self, simulation::Memory, Journal}, selection::Order, Event};
    use itl_standard::{workflow, Agent, Archive, Client, Fact, Record, Source};
    use serde_json::json;

    #[test]
    fn a_saved_workflow_and_a_saved_trial_are_the_bytes_a_tree_of_values_prints() {
        // The tree printed every object's names in order. A field declared out of that order here,
        // under another name, or kept where `Step` skips it, would change what a reader receives.
        let session = |i| Record::new(Id(i), Source::Harness, Fact::Session {
            agent: Agent { id: Id(100), client: Client::Other },
        });
        let start = |i, s| Record::new(Id(i), Source::Harness, Fact::Started {
            session: Id(s), at_ms: 0, base: None, instructions: Some([7; 32]),
        });
        let finish = |i, of, outcome| Record::new(Id(i), Source::Harness, Fact::Finished { invocation: Id(of), outcome });
        let mut log = Journal::create(Memory::default(), Archive::identity("export"), Archive).unwrap();
        let mut heads = vec![];
        let commit = |log: Journal<Archive, Memory>, heads: &mut Vec<String>, group: Vec<Record>| {
            let rows = group.into_iter().map(|input| Event { run: 0, input }).collect::<Vec<_>>();
            let offset = log.head().next;
            let log = log.commit(offset, &rows).unwrap().0;
            heads.push(log.head().sha256.clone());
            log
        };
        let read = |log: &Journal<Archive, Memory>|
            journal::history(log.bytes(), Archive::identity("export"), Archive, log.head()).unwrap();
        // A producer with an output, a consumer that continues it and also uses it and its bytes, under a
        // request; a start that never finishes, with a gap; a pick made while one candidate is pending.
        log = commit(log, &mut heads, vec![session(1), start(2, 1)]);
        log = commit(log, &mut heads, vec![finish(3, 2, Outcome::Exit(0)), workflow::output(Id(4), Id(2), [9; 32])]);
        let [edge, marker] = workflow::continuation([Id(12), Id(13)], Id(11), Id(2));
        log = commit(log, &mut heads, vec![session(10), start(11, 10), workflow::request(Id(14), Id(11), [1; 32]), edge, marker,
                               workflow::consumes(Id(15), Id(11), Id(2), None),
                               workflow::consumes(Id(16), Id(11), Id(2), Some([9; 32]))]);
        log = commit(log, &mut heads, vec![start(20, 10), Record::new(Id(21), Source::Harness, Fact::Gap { invocation: Id(20) })]);
        let pick = Workflow::read(&read(&log)).unwrap().pick(Id(30), Order::Listed, &[Id(11), Id(2)]).unwrap();
        log = commit(log, &mut heads, pick.records(&[Id(31), Id(32)]).unwrap());
        let parent = heads.len() - 1;
        log = commit(log, &mut heads, vec![finish(40, 11, Outcome::Exit(0))]);
        log = commit(log, &mut heads, vec![session(50), start(51, 50), workflow::consumes(Id(52), Id(51), Id(2), None)]);
        log = commit(log, &mut heads, vec![finish(53, 51, Outcome::Signal(9))]);
        let history = read(&log);

        let whole = Workflow::read(&history).unwrap();
        let tree = json!({"schema": "itl-workflow/v5", "workflow": whole});
        let mut saved = Vec::new();
        workflow(&mut saved, "itl-workflow/v5", &whole).unwrap();
        assert_eq!(String::from_utf8(saved).unwrap(), format!("{tree}\n"));
        // The history above has every name a step can have, and the one a workflow can leave out.
        let steps = tree["workflow"]["steps"].as_array().unwrap();
        for name in ["conversation", "pick", "request"] {
            assert!(steps.iter().any(|s| !s[name].is_null()) && steps.iter().any(|s| s.get(name).is_none()), "{name}");
        }
        assert!(steps.iter().any(|s| s["gap"] == true) && steps.iter().any(|s| !s["output"].is_null()));
        assert!(steps.iter().any(|s| s["conversation"]["also_used"] == true && !s["inputs"].as_array().unwrap().is_empty()));
        assert_eq!(tree["workflow"]["arrivals"].as_object().unwrap().len(), 1);
        assert!(steps.iter().all(|s| s.get("instructions").is_none() && s.get("finished").is_none()));
        let early = Workflow::at(&history, &heads[0]).unwrap();
        let mut saved = Vec::new();
        workflow(&mut saved, "itl-workflow/v1", &early).unwrap();
        assert_eq!(String::from_utf8(saved).unwrap(), format!("{}\n", json!({"schema": "itl-workflow/v1", "workflow": early})));
        assert!(early.arrivals.is_empty());

        // A trial: the prefix at the pick, and the attempt recorded after it with what it needs.
        let t = Trial::read(&history, &heads[parent], &history.head().sha256, Id(51)).unwrap();
        let tree = json!({"schema": "itl-trial/v6", "trial": t});
        let mut saved = Vec::new();
        trial(&mut saved, "itl-trial/v6", &t, None).unwrap();
        assert_eq!(String::from_utf8(saved).unwrap(), format!("{tree}\n"));
        assert!(!tree["trial"]["updated"].as_array().unwrap().is_empty() && tree["trial"].get("additional").is_none());
        assert_eq!(tree["trial"]["evidence"].as_array().unwrap().len(), 1);
        let more = Trial { additional: vec![Id(2)], ..Trial::read(&history, &heads[parent], &history.head().sha256, Id(51)).unwrap() };
        let starts = vec![FreshStart {
            turn: Id(11), attempt: Id(51), request: Some("01".repeat(32)), previous: Id(2), continued_from: None,
            missing_uses: vec![Id(2)], added_uses: vec![], handoffs: vec![Id(2)], missing_inputs: vec![], added_inputs: vec![],
            instructions: "same", output: "missing", original_outcome: Some(Outcome::Exit(0)), outcome: None,
            declarations: "different",
        }];
        let tree = json!({"schema": "itl-fresh/v3", "trial": more, "starts": starts});
        let mut saved = Vec::new();
        trial(&mut saved, "itl-fresh/v3", &more, Some(&starts)).unwrap();
        assert_eq!(String::from_utf8(saved).unwrap(), format!("{tree}\n"));
        assert_eq!(tree["trial"]["additional"], json!(["00000000000000000000000000000002"]));
    }
}
