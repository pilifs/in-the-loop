//! A bounded live view of the writer's private chain. No message search, projector,
//! wall clock, mutable checkout state or shared-journal cursor participates.
use crate::{events::{hooks, window::{self, Boundary}}, Result};
use itl_adapters::{git, Commit};
use itl_standard::{Id, Oid};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{collections::{BTreeSet, HashMap}, io::Write, path::Path};

#[derive(Deserialize, Serialize)]
struct Receipt {
    version: u32,
    repository: String,
    operation: Id,
    occurrence: u32,
    workspace: Option<String>,
    candidate: Oid,
    parents: Vec<Oid>,
    tree: Oid,
    snapshot: Oid,
    source: Oid,
    selected: String,
    generated: String,
    caller: Caller,
}

#[derive(Deserialize, Serialize)]
struct Caller {
    version: u32,
    #[serde(flatten)]
    link: Link,
    #[serde(skip_serializing_if = "Option::is_none")]
    gap: Option<String>,
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "basis", rename_all = "kebab-case")]
enum Link {
    ObservedCall(Boundary),
    ObservedSession { journal: String, head: String, client: String, session: Id },
    Unavailable,
}

fn digest(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
}

impl Caller {
    fn session(&self) -> Option<(&str, Id)> {
        match &self.link {
            Link::ObservedCall(b) => Some((&b.client, b.session)),
            Link::ObservedSession { client, session, .. } => Some((client, *session)),
            Link::Unavailable => None,
        }
    }

    fn valid(&self) -> bool {
        if self.version != 1 || !matches!(self.gap.as_deref(), None | Some("unavailable" | "service" | "excluded" |
            "managed" | "invalid-observation" | "session-unconfirmed" | "call-unavailable" | "call-unconfirmed" |
            "turn-unavailable" | "launch-incomplete")) { return false; }
        let (journal, head) = match &self.link {
            Link::ObservedCall(b) => (&b.journal, &b.head),
            Link::ObservedSession { journal, head, .. } => (journal, head),
            Link::Unavailable => return self.gap.is_some(),
        };
        digest(journal) && digest(head) && matches!(self.session(), Some(("codex" | "agy" | "claude", _)))
    }
}

impl Receipt {
    fn valid(&self, candidate: &Oid) -> bool {
        let width = candidate.to_string().len();
        self.version == 1 && &self.candidate == candidate && self.caller.valid()
            && self.workspace.as_deref().is_none_or(digest)
            && [&self.repository, &self.selected, &self.generated].iter().all(|s| digest(s))
            && self.parents.iter().chain([&self.tree, &self.snapshot, &self.source]).all(|oid| oid.to_string().len() == width)
    }
}

#[derive(Clone, Copy, Deserialize, Serialize, PartialEq)]
enum Kind {
    LandingRecordStarted, CommitPrepared, LandingRequested, CommitLanded, SubmissionSatisfied,
    LandingRefused, LandingRestarted, LandingGivenUp,
}

#[derive(Deserialize)]
struct Record {
    schema: String,
    version: u32,
    kind: Kind,
    inputs: Vec<Oid>,
    actor: Value,
    data: Facts,
    origin: Option<Value>,
}

#[derive(Deserialize)]
struct Facts {
    candidate: Option<Oid>,
    request: Option<Oid>,
    attempt: Option<String>,
    submission: Option<String>,
    line: Option<Oid>,
    landing: Option<Oid>,
    lost: Option<Oid>,
}

// The writer's own account of the process. Never print its raw client ID,
// service name or other metadata, and never upgrade it to a hook observation.
fn actor(value: &Value) -> String {
    match (value["kind"].as_str(), value["known"].as_str()) {
        (Some("agent"), Some("session")) => match (value["client"].as_str(), value["id"].as_str()) {
            (Some(name @ ("codex" | "claude" | "agy")), Some(id)) if !id.is_empty() =>
                format!("{name} {}", hooks::session(name, id)),
            _ => "agent".into(),
        },
        (Some("person"), Some("terminal")) => "person".into(),
        (Some("service"), _) => "service".into(),
        _ => "unknown".into(),
    }
}

#[derive(Serialize)]
struct Event {
    record: String,
    kind: Kind,
    actor: String,
    inputs: Vec<Oid>,
    request: Option<Oid>,
    landing: Option<Oid>,
    line: Option<Oid>,
}

#[derive(Serialize)]
struct Origin {
    record: String,
    receipt: Receipt,
    after: Option<String>,
    turns: Vec<Id>,
    #[serde(skip)]
    previous: Option<Boundary>,
}

#[derive(Serialize)]
struct Report {
    schema: &'static str,
    commit: Oid,
    tree: Oid,
    parents: Vec<Oid>,
    record_head: Option<String>,
    origins: Vec<Origin>,
    events: Vec<Event>,
    gaps: BTreeSet<&'static str>,
}

impl Report {
    fn new(commit: Commit, tree: String) -> Result<Self> {
        Ok(Self {
            schema: "itl-commit-origins/v1", commit: commit.id.try_into()?, tree: tree.try_into()?,
            parents: commit.parents.into_iter().map(Oid::try_from).collect::<std::result::Result<_, _>>()?,
            record_head: None, origins: vec![], events: vec![], gaps: BTreeSet::new(),
        })
    }

    // Only the current contiguous generation can order operations. Within it,
    // a disposition answers its actual inputs, never every matching candidate.
    fn reduce(&mut self, rows: Vec<git::Message>, omitted: bool) {
        self.record_head = rows.first().map(|row| row.id.clone());
        if rows.is_empty() { self.gaps.insert("no-writer-record"); return; }
        let mut history = Vec::new();
        let mut started = false;
        for row in rows {
            let Ok(r) = serde_json::from_str::<Record>(&row.text) else {
                self.gaps.insert("unreadable-record"); break;
            };
            if r.schema != "itl-landing-record/v1" || r.version != 1 {
                self.gaps.insert("unsupported-record"); break;
            }
            if r.kind == Kind::LandingRecordStarted {
                if r.data.lost.is_some() || !r.inputs.is_empty() { self.gaps.insert("record-restarted"); }
                started = true;
                break;
            }
            history.push((row.id, r));
        }
        if !started { self.gaps.insert(if omitted { "older-records-omitted" } else { "record-start-unknown" }); }
        history.reverse();
        let mut requests = HashMap::new();
        let mut successful = HashMap::new();
        let mut receipts = Vec::new();
        for (seq, (id, row)) in history.into_iter().enumerate() {
            use Kind::*;
            let data = row.data;
            let who = actor(&row.actor);
            let mut relevant = data.candidate.as_ref() == Some(&self.commit);
            if matches!(row.kind, CommitPrepared | LandingRequested) {
                if let (Some(candidate), Some(attempt), Some(submission)) = (&data.candidate, &data.attempt, &data.submission) {
                    requests.insert(id.clone(), (candidate.clone(), attempt.clone(), submission.clone()));
                    if row.kind == CommitPrepared { successful.insert(id.clone(), seq); }
                    if let Some(raw) = row.origin {
                        let valid = serde_json::from_value::<Receipt>(raw).ok().filter(|r| r.valid(candidate)
                            && data.request.is_some() && (!relevant || r.tree == self.tree && r.parents == self.parents));
                        if let Some(receipt) = valid {
                            let conflict = receipt.caller.session().is_some_and(|(client, session)|
                                who != "unknown" && who != format!("{client} {session}"));
                            if !conflict { receipts.push((seq, id.clone(), receipt)); }
                            else if relevant { self.gaps.insert("actor-conflict"); }
                        } else if relevant { self.gaps.insert("invalid-receipt"); }
                    }
                }
            } else {
                if row.kind == CommitLanded && data.line.as_ref() == Some(&self.commit) { relevant = true; }
                for input in &row.inputs {
                    let key = input.to_string();
                    let Some((candidate, attempt, submission)) = requests.get(&key) else { continue };
                    if data.attempt.as_ref() != Some(attempt) || data.submission.as_ref() != Some(submission) { continue; }
                    if row.kind == CommitLanded && data.line.as_ref() == Some(candidate) {
                        successful.entry(key).or_insert(seq);
                    }
                    relevant |= candidate == &self.commit;
                }
            }
            if relevant {
                self.events.push(Event { record: id, actor: who, kind: row.kind, inputs: row.inputs,
                                         request: data.request, landing: data.landing, line: data.line });
            }
        }

        // An acknowledged preparation closes its interval immediately. A direct
        // attempt closes one only on its own landing. Neither stale attempts nor
        // an "already present" reply consumes a turn.
        let mut prior = HashMap::new();
        for (seq, id, receipt) in receipts {
            let target = receipt.candidate == self.commit;
            let mut previous = None;
            if let (Some(space), Link::ObservedCall(b)) = (&receipt.workspace, &receipt.caller.link) {
                let stream = (receipt.repository.clone(), space.clone(), b.journal.clone(), b.session, b.launch, b.agent);
                if target {
                    if let Some((end, record, boundary)) = prior.get(&stream) {
                        if *end < seq && ordered(boundary, b) { previous = Some((String::clone(record), Boundary::clone(boundary))); }
                        else { self.gaps.insert("ambiguous-order"); }
                    } else { self.gaps.insert("previous-boundary-unknown"); }
                }
                if let Some(&end) = successful.get(&id) { prior.insert(stream, (end, id.clone(), b.clone())); }
            }
            if target {
                let (after, previous) = previous.unzip();
                self.origins.push(Origin { record: id, receipt, after, previous, turns: vec![] });
            }
        }
        if self.origins.is_empty() { self.gaps.insert("no-origin-receipt"); }
    }

    fn expand(&mut self, root: &Path) {
        for origin in &mut self.origins {
            let Link::ObservedCall(through) = &origin.receipt.caller.link else { continue };
            if self.gaps.contains("ambiguous-order") || origin.receipt.workspace.is_none() { continue; }
            match window::turns(root, through, origin.previous.as_ref()) {
                Ok(turns) => origin.turns = turns,
                Err(_) => { self.gaps.insert("turn-window-unavailable"); }
            }
        }
    }

    fn print(&self, out: &mut impl Write) -> Result<()> {
        writeln!(out, "{}  ·  writer evidence for this commit", self.commit)?;
        for event in &self.events {
            use Kind::*;
            let action = match event.kind {
                CommitPrepared => "Prepared", LandingRequested => "Requested", CommitLanded => "Landed",
                SubmissionSatisfied => "Satisfied", LandingRefused => "Refused", LandingRestarted => "Restarted",
                LandingGivenUp => "Given up", LandingRecordStarted => continue,
            };
            let line = event.line.as_ref().map(|id| format!("  ·  line {id}")).unwrap_or_default();
            writeln!(out, "{action:<10} {}  ·  record {}{line}", event.actor, &event.record[..12])?;
            for origin in self.origins.iter().filter(|o| o.record == event.record) {
                let caller = &origin.receipt.caller;
                if let Some((client, session)) = caller.session() { writeln!(out, "  Caller   {client} {session}")?; }
                if let Link::ObservedCall(b) = &caller.link {
                    writeln!(out, "  Call     {}  ·  event {} in {}", b.call, b.offset, &b.journal[..12])?;
                    if let Some(turn) = b.turn { writeln!(out, "  Turn     {turn}")?; }
                    if !origin.turns.is_empty() {
                        let start = origin.after.as_ref().map(|id| format!("after record {}", &id[..12]))
                            .unwrap_or_else(|| "from recorded launch".into());
                        writeln!(out, "  Turns    {} {start}, through this call", origin.turns.len())?;
                        for turn in origin.turns.iter().take(8) { writeln!(out, "           {turn}")?; }
                        if origin.turns.len() > 8 { writeln!(out, "           …  use --json for the complete interval")?; }
                    }
                }
                if let Some(reason) = &caller.gap { writeln!(out, "  Gap      {reason}")?; }
            }
        }
        for gap in &self.gaps { writeln!(out, "Gap        {gap}")?; }
        if let Some(head) = &self.record_head { writeln!(out, "Through    writer record {head}")?; }
        Ok(())
    }
}

fn ordered(earlier: &Boundary, later: &Boundary) -> bool {
    earlier.offset < later.offset || (earlier.offset == later.offset && earlier.call == later.call && earlier.head == later.head)
}

pub fn show(root: &Path, commit: Commit, json: bool, out: &mut impl Write) -> Result<()> {
    let tree = git::tree(root, &commit.id)?;
    let mut report = Report::new(commit, tree)?;
    match git::landing_records(root) {
        Ok((records, older)) => report.reduce(records, older),
        Err(_) => { report.gaps.insert("writer-record-unavailable"); }
    }
    report.expand(root);
    if json {
        serde_json::to_writer(&mut *out, &report)?;
        writeln!(out)?;
        Ok(())
    } else { report.print(out) }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn oid(n: usize) -> String { format!("{n:040x}") }

    fn message(id: usize, kind: &str, inputs: &[usize], data: Value, origin: Value) -> git::Message {
        let inputs: Vec<_> = inputs.iter().copied().map(oid).collect();
        let text = json!({"schema":"itl-landing-record/v1", "version":1, "kind":kind, "inputs":inputs,
                          "actor":{"kind":"unknown"}, "data":data, "journal":oid(0), "origin":origin});
        git::Message { id: oid(id), seconds: 1, text: text.to_string() }
    }

    fn start() -> git::Message {
        message(1, "LandingRecordStarted", &[], json!({"line":oid(0),"landing":oid(0)}), Value::Null)
    }

    fn request(id: usize, kind: &str, candidate: usize, offset: u64) -> git::Message {
        let data = json!({"candidate":oid(candidate), "attempt":id.to_string(), "submission":"same", "request":oid(id+100)});
        let origin = json!({"version":1, "operation":Id(id as u128), "occurrence":0, "repository":"1".repeat(64),
            "workspace":"2".repeat(64), "tree":oid(9), "parents":[oid(0)], "snapshot":oid(0), "source":oid(0),
            "selected":"3".repeat(64), "generated":"4".repeat(64), "candidate":oid(candidate),
            "caller":{"version":1, "basis":"observed-call", "journal":"5".repeat(64), "head":"6".repeat(64),
                      "client":"codex", "session":Id(1), "launch":Id(2), "call":Id(offset as u128), "turn":Id(4), "offset":offset}});
        message(id, kind, &[], data, origin)
    }

    fn answer(id: usize, kind: &str, input: usize, line: usize) -> git::Message {
        message(id, kind, &[input], json!({"attempt":input.to_string(), "submission":"same", "line":oid(line),
                                           "landing":oid(id+100)}), Value::Null)
    }

    fn reduce(candidate: usize, mut rows: Vec<git::Message>) -> Report {
        let mut report = Report::new(Commit { id: oid(candidate), parents: vec![oid(0)] }, oid(9)).unwrap();
        rows.reverse();
        report.reduce(rows, false);
        report
    }

    #[test]
    fn only_an_observed_success_closes_the_previous_interval() {
        let report = reduce(14, vec![
            start(), request(2, "LandingRequested", 11, 1), answer(3, "CommitLanded", 2, 11),
            request(4, "LandingRequested", 12, 2), answer(5, "LandingRestarted", 4, 11),
            request(6, "LandingRequested", 13, 3), answer(7, "SubmissionSatisfied", 6, 11),
            request(8, "CommitPrepared", 14, 4), request(9, "CommitPrepared", 14, 4),
            answer(10, "SubmissionSatisfied", 8, 15),
        ]);
        assert_eq!(report.origins.len(), 2);
        assert_eq!(report.origins[0].after, Some(oid(2)));
        assert_eq!(report.origins[1].after, Some(oid(8)));
        assert_eq!(report.events.iter().map(|e| &e.record).collect::<Vec<_>>(), [&oid(8), &oid(9), &oid(10)]);
        assert!(report.gaps.is_empty());
    }

    #[test]
    fn a_merge_cannot_inherit_the_receipt_of_the_incoming_tip() {
        let report = reduce(15, vec![start(), request(2, "CommitPrepared", 14, 1),
            message(3, "LandingRequested", &[], json!({"candidate":oid(15), "attempt":"3", "submission":"same"}), Value::Null),
            answer(4, "CommitLanded", 3, 15), answer(5, "SubmissionSatisfied", 2, 15)]);
        assert!(report.origins.is_empty() && report.gaps.contains("no-origin-receipt"));
        assert_eq!(report.events.iter().map(|e| &e.record).collect::<Vec<_>>(), [&oid(3), &oid(4)]);
    }

    #[test]
    fn an_invalid_receipt_or_a_discontinuity_leaves_a_gap() {
        let mut bad = request(2, "CommitPrepared", 12, 1);
        bad.text = bad.text.replace(&oid(9), &oid(8));
        let report = reduce(12, vec![start(), bad]);
        assert!(report.origins.is_empty() && report.gaps.contains("invalid-receipt"));
        let report = reduce(12, vec![request(1, "CommitPrepared", 11, 2), request(2, "CommitPrepared", 12, 1)]);
        assert!(report.gaps.contains("ambiguous-order") && report.gaps.contains("record-start-unknown"));
        assert_eq!(report.origins[0].after, None);
    }
}
