//! A bounded live view of the writer's private chain. No message search, projector,
//! wall clock, mutable checkout state or shared-journal cursor participates.
mod collaboration;
mod index;
mod integration;
mod native;
pub(crate) mod links;
pub(crate) mod live;
use integration::Integration;
use crate::{events::{hooks, window::{self, Boundary}}, Result};
use itl_adapters::{git, Commit};
use itl_standard::{Id, Oid};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{collections::{BTreeSet, HashMap, HashSet}, io::Write, path::Path};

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
    WorkerStart(crate::events::worker::Pending),
    ManagedAttempt {
        client: String, journal: String, head: String, offset: u64, session: Id,
        launch: Id, start: String, wrapper_session: Id, attempt: Id, selection: Id, supplied: Id, binding: Id,
    },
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
            Link::ObservedSession { client, session, .. } | Link::ManagedAttempt { client, session, .. } => Some((client, *session)),
            Link::Unavailable | Link::WorkerStart(_) => None,
        }
    }

    fn valid(&self) -> bool {
        if self.version != 1 || !matches!(self.gap.as_deref(), None | Some("unavailable" | "service" | "excluded" |
            "managed" | "invalid-observation" | "session-unconfirmed" | "call-unavailable" | "call-unconfirmed" |
            "turn-unavailable" | "launch-incomplete")) { return false; }
        let (journal, head) = match &self.link {
            Link::ObservedCall(b) => (&b.journal, &b.head),
            Link::ObservedSession { journal, head, .. } => (journal, head),
            Link::ManagedAttempt { client, journal, head, start, .. } => {
                if client != "codex" || !digest(start) || self.gap.as_deref() != Some("turn-unavailable") { return false; }
                (journal, head)
            }
            Link::WorkerStart(p) => return matches!(p.client.as_str(), "opencode" | "pi")
                && digest(&p.head) && digest(&p.journal) && self.gap.is_none() && p.offset > 0,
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
    integration: Option<Value>,
}

#[derive(Deserialize)]
struct Facts {
    before: Option<Oid>,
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

// agy files its hooks under the root conversation. The writer identifies
// the child running the command. Compare the child in that root's namespace.
fn agrees(who: &Value, b: &Boundary) -> bool {
    if let ("agy", Some(child)) = (b.client.as_str(), b.agent) {
        return who["kind"] == "agent" && who["known"] == "session" && who["client"] == "agy"
            && who["id"].as_str().is_some_and(|id| !id.is_empty() && hooks::agent_handle(b.session, id) == child);
    }
    actor(who) == format!("{} {}", b.client, b.session)
}

fn conflicts(who: &Value, caller: &Caller) -> bool {
    if who["kind"] == "unknown" { return false; }
    match &caller.link {
        Link::ObservedCall(b) => !agrees(who, b),
        Link::ObservedSession { client, session, .. } | Link::ManagedAttempt { client, session, .. } => actor(who) != format!("{client} {session}"),
        Link::WorkerStart(_) => true, // Only an unknown actor can carry a pending host pointer.
        Link::Unavailable => false,
    }
}

#[derive(Serialize)]
struct Event {
    record: String,
    // Validate the relay against the source, without printing private metadata.
    #[serde(skip)]
    relay: Value,
    kind: Kind,
    actor: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    integration: Option<Integration>,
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
    #[serde(skip_serializing_if = "Option::is_none")]
    tools: Option<Vec<window::Call>>,
    #[serde(skip)]
    window: Window,
}

// No earlier marker in an intact history differs from a known interruption.
// Only the former permits showing the partial history from launch.
enum Window { Launch, After(Boundary, bool), Withheld }

struct Operation {
    record: String,
    seq: usize,
    end: Option<usize>,
    actor: Value,
    receipt: Option<Receipt>,
    conflict: bool,
    integration: bool,
    related: bool,
}

impl Operation {
    // Missing evidence can narrow which intervals it interrupts, but it
    // cannot authorize a positive link. Consider both sides of a conflict.
    fn interrupts(&self, target: &Receipt, through: &Boundary) -> bool {
        if let Some(r) = &self.receipt {
            if r.repository != target.repository || r.workspace.is_some() && r.workspace != target.workspace {
                return false;
            }
            if let Some((client, session)) = r.caller.session() {
                let same = client == through.client && session == through.session;
                if !self.conflict || same { return same; }
            }
        }
        matches!(actor(&self.actor).as_str(), "unknown" | "agent") || agrees(&self.actor, through)
    }

    fn window(&self, target: &Receipt, earlier: &[Operation], intact: bool) -> (Window, Option<String>, Option<&'static str>) {
        let Link::ObservedCall(through) = &target.caller.link else { return (Window::Withheld, None, None) };
        let blocked = |gap| (Window::Withheld, None, Some(gap));
        if target.workspace.is_none() { return blocked("workspace-unknown"); }

        // Retain the greatest observed offset even across an interruption.
        // A later well-ordered success provides a fresh lower bound.
        let mut high: Option<(&Operation, &Boundary)> = None;
        let mut gap = None;
        for op in earlier {
            let Some(end) = op.end else { continue };
            if op.integration { continue; }
            let marker = op.receipt.as_ref().filter(|_| !op.conflict).and_then(|r| match &r.caller.link {
                Link::ObservedCall(b) if r.workspace.is_some() => Some((r, b)),
                _ => None,
            });
            let Some((r, b)) = marker else {
                if op.interrupts(target, through) { gap = Some("previous-boundary-interrupted"); }
                continue;
            };
            if r.repository != target.repository || r.workspace != target.workspace || !b.same_stream(through) { continue; }
            if end >= self.seq { return blocked("ambiguous-order"); }
            if high.is_some_and(|(_, old)| !ordered(old, b)) {
                gap = Some("ambiguous-order");
                continue;
            }
            high = Some((op, b));
            gap = None;
        }
        if let Some(reason) = gap { return blocked(reason); }
        match high {
            Some((op, b)) if ordered(b, through) => {
                let incomplete = target.caller.gap.as_deref() == Some("launch-incomplete")
                    || op.receipt.as_ref().and_then(|r| r.caller.gap.as_deref()) == Some("launch-incomplete");
                (Window::After(b.clone(), incomplete), Some(op.record.clone()), None)
            }
            Some(_) => blocked("ambiguous-order"),
            None if intact => (Window::Launch, None, Some("previous-boundary-unknown")),
            None => blocked("previous-boundary-unknown"),
        }
    }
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
    fn reduce(&mut self, rows: Vec<git::Message>, omitted: bool, mut ancestry: impl FnMut(&Oid) -> Option<Vec<Oid>>) {
        self.record_head = rows.first().map(|row| row.id.clone());
        if rows.is_empty() { self.gaps.insert("no-writer-record"); return; }
        let mut history = Vec::new();
        let mut started = false;
        let count = rows.len();
        for row in rows {
            let Ok(r) = serde_json::from_str::<Record>(&row.text) else {
                self.gaps.insert("unreadable-record"); break;
            };
            if r.schema != "itl-landing-record/v1" || r.version != 1 {
                self.gaps.insert("unsupported-record"); break;
            }
            if r.kind == Kind::LandingRecordStarted {
                if r.data.lost.is_some() || !r.inputs.is_empty() || history.len() + 1 < count || omitted {
                    self.gaps.insert("record-restarted");
                }
                started = true;
                break;
            }
            history.push((row.id, r, row.text));
        }
        if !started { self.gaps.insert(if omitted { "older-records-omitted" } else { "record-start-unknown" }); }
        history.reverse();
        let intact = self.gaps.is_empty();
        let mut requests = HashMap::new();
        let mut frozen = HashMap::new();
        let mut operations: Vec<Operation> = Vec::new();
        for (seq, (id, row, raw)) in history.into_iter().enumerate() {
            use Kind::*;
            let data = row.data;
            let who = actor(&row.actor);
            let mut relevant = data.candidate.as_ref() == Some(&self.commit);
            let mut integration = None;
            let mut selecting = false;
            if let Some(raw) = row.integration {
                let parsed = serde_json::from_value::<Integration>(raw).ok();
                // Even a different commit can interrupt this producer. A
                // malformed selection is never grounds for skipping it.
                selecting = row.kind == LandingRequested && row.origin.is_none()
                    && data.request.as_ref().is_some_and(|pin| pin.to_string().len() == id.len())
                    && parsed.as_ref().zip(data.before.as_ref()).zip(data.candidate.as_ref())
                        .is_some_and(|((i, before), candidate)| candidate.to_string().len() == id.len() && i.valid(before, candidate));
                let mentions = parsed.as_ref().is_some_and(|i| i.incoming == self.commit || i.resolutions.contains(&self.commit));
                if relevant || mentions {
                    if selecting {
                        integration = parsed.and_then(|action| {
                            action.checked(data.before.as_ref()?, data.candidate.as_ref()?, |oid| {
                                if oid == &self.commit { Some(self.parents.clone()) } else { ancestry(oid) }
                            })
                        });
                    }
                    if integration.is_none() { self.gaps.insert("integration-unverified"); }
                    relevant |= integration.is_some();
                }
            }
            if matches!(row.kind, CommitPrepared | LandingRequested) {
                if let (Some(candidate), Some(attempt), Some(submission)) = (&data.candidate, &data.attempt, &data.submission) {
                    // A process retry can get a fresh request event after a
                    // refusal or crash. It still uses the same immutable pin.
                    let next = operations.len();
                    let production = match &data.request {
                        Some(pin) => *frozen.entry((pin.clone(), candidate.clone(), attempt.clone(), submission.clone()))
                            .or_insert(next),
                        None => next,
                    };
                    requests.insert(id.clone(), (candidate.clone(), attempt.clone(), submission.clone(), production));
                    if production == next {
                        let receipt = row.origin.and_then(|raw| {
                            let parsed = serde_json::from_value::<Receipt>(raw).ok().filter(|r| r.valid(candidate)
                                && data.request.is_some() && (!relevant || r.tree == self.tree && r.parents == self.parents));
                            if relevant && parsed.is_none() { self.gaps.insert("invalid-receipt"); }
                            parsed
                        });
                        let conflict = receipt.as_ref().is_some_and(|r| conflicts(&row.actor, &r.caller));
                        if relevant && conflict { self.gaps.insert("actor-conflict"); }
                        operations.push(Operation { record: id.clone(), seq, end: (row.kind == CommitPrepared).then_some(seq),
                                                    actor: row.actor, receipt, conflict, integration: selecting,
                                                    related: integration.is_some() });
                    } else {
                        relevant |= operations[production].related;
                    }
                }
            } else {
                if row.kind == CommitLanded && data.line.as_ref() == Some(&self.commit) { relevant = true; }
                for input in &row.inputs {
                    let Some((candidate, attempt, submission, production)) = requests.get(&input.to_string()) else { continue };
                    if data.attempt.as_ref() != Some(attempt) || data.submission.as_ref() != Some(submission) { continue; }
                    if row.kind == CommitLanded && data.line.as_ref() == Some(candidate) {
                        operations[*production].end.get_or_insert(seq);
                    }
                    relevant |= candidate == &self.commit || operations[*production].related;
                }
            }
            if relevant {
                let mut relay = serde_json::from_str::<Value>(&raw).unwrap_or_default();
                if let Some(data) = relay["data"].as_object_mut() { data.remove("process"); }
                self.events.push(Event { record: id, relay, actor: who, kind: row.kind, integration, inputs: row.inputs,
                                         request: data.request, landing: data.landing, line: data.line });
            }
        }

        // Walk targets back to front so the earlier operations are still
        // available when a single OID has more than one origin.
        while let Some(mut op) = operations.pop() {
            let Some(receipt) = op.receipt.take().filter(|r| r.candidate == self.commit && !op.conflict) else { continue };
            let (window, after, gap) = op.window(&receipt, &operations, intact);
            self.gaps.extend(gap);
            self.origins.push(Origin { record: op.record, receipt, after, window, turns: vec![], tools: None });
        }
        self.origins.reverse();
        if self.origins.is_empty() { self.gaps.insert("no-origin-receipt"); }
    }

    fn expand(&mut self, root: &Path, tools: bool) {
        for origin in &mut self.origins {
            let Link::ObservedCall(through) = &origin.receipt.caller.link else { continue };
            let after = match &origin.window {
                Window::Withheld => continue,
                Window::Launch => None,
                Window::After(b, _) if b.same_launch(through) => Some(b),
                Window::After(b, incomplete) => match window::continuation(root, through, b, *incomplete) {
                    Ok(Some(interval)) => {
                        origin.turns = interval.turns;
                        origin.tools = tools.then_some(interval.calls);
                        continue;
                    }
                    Ok(None) => {
                        origin.after = None;
                        self.gaps.insert("previous-boundary-unknown");
                        None
                    }
                    Err(_) => {
                        origin.after = None;
                        self.gaps.insert("continuation-unverified");
                        continue;
                    }
                },
            };
            match window::turns(root, through, after) {
                Ok(interval) => {
                    origin.turns = interval.turns;
                    origin.tools = tools.then_some(interval.calls);
                }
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
            if let Some(integration) = &event.integration { writeln!(out, "  Selected {integration}")?; }
            for origin in self.origins.iter().filter(|o| o.record == event.record) {
                let caller = &origin.receipt.caller;
                if let Some((client, session)) = caller.session() { writeln!(out, "  Caller   {client} {session}")?; }
                if let Link::ManagedAttempt { attempt, selection, binding, .. } = &caller.link {
                    writeln!(out, "  Attempt  {attempt}  ·  selection {selection}  ·  binding {binding}")?;
                }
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
    earlier.offset < later.offset || earlier == later
}

fn read(root: &Path, commit: Commit) -> Result<Report> {
    let tree = git::tree(root, &commit.id)?;
    let mut report = Report::new(commit, tree)?;
    match index::read(root, &HashSet::from([report.commit.to_string().as_str()]), true) {
        Ok((records, older)) => {
            // Only follow explicit integration references to the selected
            // object. Bound repeated stale attempts and long resolution chains.
            let mut parents = HashMap::new();
            report.reduce(records, older, |oid| {
                if parents.len() >= 32 && !parents.contains_key(oid) { return None; }
                parents.entry(oid.clone()).or_insert_with(|| {
                    let commit = git::resolve(root, &oid.to_string()).ok()?;
                    commit.parents.into_iter().map(|p| Oid::try_from(p).ok()).collect::<Option<Vec<_>>>()
                }).clone()
            });
        }
        Err(_) => { report.gaps.insert("writer-record-unavailable"); }
    }
    Ok(report)
}

/// Pin the writer once for all ambiguous message references, including
/// those brought in by a merge. Each reference keeps its own commit ID.
pub(crate) fn calls(root: &Path, wanted: &HashSet<&str>) -> Result<HashMap<String, Vec<Boundary>>> {
    let mut calls = HashMap::<String, Vec<Boundary>>::new();
    if wanted.is_empty() { return Ok(calls); }
    let (rows, _) = index::read(root, wanted, false)?;
    let mut objects = HashMap::new();
    for row in rows {
        let r: Record = serde_json::from_str(&row.text)?;
        if r.schema != "itl-landing-record/v1" || r.version != 1 { return Err("unsupported writer history".into()); }
        if r.kind == Kind::LandingRecordStarted { break; }
        let (Some(candidate), Some(origin)) = (r.data.candidate, r.origin) else { continue };
        let oid = candidate.to_string();
        if !wanted.contains(oid.as_str()) { continue; }
        let receipt: Receipt = serde_json::from_value(origin)?;
        if !matches!(r.kind, Kind::LandingRequested | Kind::CommitPrepared) || r.data.request.is_none()
            || !receipt.valid(&candidate) || conflicts(&r.actor, &receipt.caller) {
            return Err("unverified origin".into());
        }
        let Link::ObservedCall(b) = receipt.caller.link else { continue };
        if !objects.contains_key(&oid) {
            if objects.len() >= 32 { return Err("too many named origins".into()); }
            objects.insert(oid.clone(), (git::tree(root, &oid)?, git::resolve(root, &oid)?.parents));
        }
        let (tree, parents) = &objects[&oid];
        if receipt.tree.to_string() != *tree || !receipt.parents.iter().map(ToString::to_string).eq(parents.iter().cloned()) {
            return Err("different origin object".into());
        }
        calls.entry(oid).or_default().push(b);
    }
    Ok(calls)
}

pub fn show(root: &Path, commit: Commit, json: bool, out: &mut impl Write) -> Result<()> {
    let mut report = read(root, commit)?;
    // Only the pinned view can verify an offline worker checkpoint.
    report.origins.retain(|o| !matches!(o.receipt.caller.link, Link::WorkerStart(_)));
    report.expand(root, false);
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

    #[test]
    fn a_mixed_relay_keeps_the_same_qualified_inputs_in_shared_order() {
        use itl_work::Inputs;
        let source = [Oid::try_from(oid(1)).unwrap(), Oid::try_from(oid(2)).unwrap()];
        let check = |journal: &str, external: usize| {
            let shared: Inputs = serde_json::from_value(json!([
                {"in":journal,"id":oid(external)}, format!("landing-record/{}", oid(2))
            ])).unwrap();
            live::same_inputs(&source, &shared.0)
        };
        assert!(check("landing-record", 1));
        assert!(!check("another", 1));
        assert!(!check("landing-record", 2));
    }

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
        report.reduce(rows, false, |_| None);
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

    fn changed(mut row: git::Message, edit: impl FnOnce(&mut Value)) -> git::Message {
        let mut data = serde_json::from_str(&row.text).unwrap();
        edit(&mut data);
        row.text = data.to_string();
        row
    }

    #[test]
    fn a_landing_after_refusal_closes_only_the_original_pinned_attempt() {
        let retried = |pin| {
            let retry = changed(request(5, "LandingRequested", 12, 2), |v| {
                v["data"]["attempt"] = json!("3");
                v["data"]["request"] = json!(oid(pin));
                v["inputs"] = json!([oid(4)]);
                v["origin"] = Value::Null;
                v["actor"] = json!({"kind":"service"});
            });
            reduce(13, vec![
                start(), request(2, "CommitPrepared", 11, 1), request(3, "LandingRequested", 12, 2),
                answer(4, "LandingRefused", 3, 11), retry,
                changed(answer(6, "CommitLanded", 5, 12), |v| v["data"]["attempt"] = json!("3")),
                request(7, "CommitPrepared", 13, 3),
            ])
        };
        assert_eq!(retried(103).origins[0].after, Some(oid(3)));
        assert_eq!(retried(105).origins[0].after, Some(oid(2)));
    }

    #[test]
    fn a_success_without_a_marker_blocks_only_the_affected_window() {
        let session = json!({"version":1, "basis":"observed-session", "client":"codex", "journal":"5".repeat(64),
                             "head":"6".repeat(64), "session":Id(1), "gap":"call-unconfirmed"});
        let missing = json!({"version":1, "basis":"unavailable", "gap":"unavailable"});
        let sequence = |middle| vec![start(), request(2, "CommitPrepared", 11, 1), middle,
            request(4, "CommitPrepared", 13, 3), request(5, "CommitPrepared", 14, 4)];
        let middle = || request(3, "CommitPrepared", 12, 2);
        for row in [
            changed(middle(), |v| v["origin"]["caller"] = session.clone()),
            changed(middle(), |v| v["origin"]["caller"] = missing),
            changed(middle(), |v| v["origin"] = Value::Null),
            changed(middle(), |v| v["origin"]["version"] = json!(2)),
            changed(middle(), |v| v["actor"] = json!({"kind":"agent","known":"session","client":"codex","id":"other"})),
        ] {
            let report = reduce(13, sequence(row));
            assert!(report.gaps.contains("previous-boundary-interrupted"));
            assert!(matches!(report.origins[0].window, Window::Withheld));
            assert!(report.origins[0].after.is_none());
        }
        let next = reduce(14, sequence(changed(middle(), |v| v["origin"] = Value::Null)));
        assert_eq!(next.origins[0].after, Some(oid(4)));
        assert!(next.gaps.is_empty());
        for row in [
            changed(middle(), |v| {
                v["origin"]["workspace"] = json!("7".repeat(64));
                v["origin"]["caller"] = session.clone();
            }),
            changed(middle(), |v| {
                v["actor"] = json!({"kind":"service"});
                v["origin"] = Value::Null;
            }),
            changed(middle(), |v| {
                v["actor"] = json!({"kind":"agent","known":"session","client":"codex","id":"other"});
                v["origin"] = Value::Null;
            }),
        ] {
            let report = reduce(13, sequence(row));
            assert_eq!(report.origins[0].after, Some(oid(2)));
            assert!(report.gaps.is_empty());
        }
    }

    #[test]
    fn a_late_marker_never_rewinds_a_producer_or_suppresses_an_independent_origin() {
        let report = reduce(13, vec![
            start(), request(2, "CommitPrepared", 11, 10), request(3, "CommitPrepared", 12, 5),
            request(4, "CommitPrepared", 13, 15), request(5, "CommitPrepared", 13, 16),
        ]);
        assert!(report.gaps.contains("ambiguous-order"));
        assert_eq!(report.origins[0].after, None);
        assert!(matches!(report.origins[0].window, Window::Withheld));
        assert_eq!(report.origins[1].after, Some(oid(4)));
        assert!(matches!(report.origins[1].window, Window::After(..)));
        let partial = reduce(11, vec![request(2, "CommitPrepared", 11, 10)]);
        assert!(matches!(partial.origins[0].window, Window::Withheld));
    }

    #[test]
    fn an_agy_child_must_match_the_agent_in_the_recorded_root_session() {
        let child = |name: &str| changed(request(2, "CommitPrepared", 11, 1), |v| {
            v["actor"] = json!({"kind":"agent","known":"session","client":"agy","id":name});
            let caller = &mut v["origin"]["caller"];
            caller["client"] = json!("agy");
            caller["agent"] = json!(hooks::agent_handle(Id(1), "child"));
        });
        let matched = reduce(11, vec![start(), child("child")]);
        assert_eq!(matched.origins.len(), 1);
        assert!(!matched.gaps.contains("actor-conflict"));
        let other = reduce(11, vec![start(), child("sibling")]);
        assert!(other.origins.is_empty() && other.gaps.contains("actor-conflict"));
    }

    #[test]
    fn a_managed_receipt_identifies_the_attempt_without_taking_a_native_turn() {
        let caller = json!({
            "version":1, "basis":"managed-attempt", "client":"codex", "gap":"turn-unavailable",
            "journal":"5".repeat(64), "head":"6".repeat(64), "offset":12, "start":"7".repeat(64),
            "session":Id(1), "launch":Id(2), "wrapper_session":Id(3), "attempt":Id(4),
            "selection":Id(5), "supplied":Id(6), "binding":Id(7)
        });
        let row = changed(request(3, "CommitPrepared", 12, 2), |v| v["origin"]["caller"] = caller.clone());
        let report = reduce(12, vec![start(), request(2, "CommitPrepared", 11, 1), row]);
        let found = json!(report)["origins"][0].clone();
        assert_eq!(found["receipt"]["caller"], caller);
        assert!(found["after"].is_null() && found["turns"] == json!([]));
        let mut out = Vec::new();
        report.print(&mut out).unwrap();
        let said = String::from_utf8(out).unwrap();
        assert!(said.contains("Attempt") && said.contains("turn-unavailable") && !said.contains("  Call     "));
    }

    #[test]
    fn an_integration_connects_the_tip_and_resolution_to_the_actual_merge() {
        let make = |target: usize, right: usize| {
            let request = changed(message(3, "LandingRequested", &[], json!({
                "submission":"same", "attempt":"3", "before":oid(20), "candidate":oid(25), "request":oid(50)
            }), Value::Null), |v| v["integration"] = json!({
                "version":1, "incoming":oid(11), "resolutions":[oid(15)], "generated":true, "candidate":oid(25)
            }));
            let parents = |n| match n { 25 => vec![oid(20), oid(15)], 15 => vec![oid(9), oid(right)], _ => vec![oid(0)] };
            let mut report = Report::new(Commit { id: oid(target), parents: parents(target) }, oid(9)).unwrap();
            report.reduce(vec![answer(4, "CommitLanded", 3, 25), request,
                self::request(2, "CommitPrepared", 11, 1), start()], false, |id| {
                    let n = if id.to_string() == oid(25) { 25 } else { 15 };
                    Some(parents(n).into_iter().map(|p| Oid::try_from(p).unwrap()).collect())
                });
            report
        };
        for target in [11, 15, 25] {
            let report = make(target, 11);
            assert_eq!(report.origins.len(), usize::from(target == 11));
            let request = report.events.iter().find(|event| event.kind == Kind::LandingRequested).unwrap();
            let integration = request.integration.as_ref().unwrap();
            assert_eq!(integration.incoming.to_string(), oid(11));
            assert_eq!(integration.resolutions[0].to_string(), oid(15));
            assert!(integration.generated && report.events.last().unwrap().kind == Kind::CommitLanded);
        }
        let wrong = make(11, 13);
        assert!(wrong.gaps.contains("integration-unverified"));
        assert_eq!(wrong.events.len(), 1);
    }

    #[test]
    fn a_malformed_selection_cannot_hide_an_interruption() {
        let incoming = json!({"version":1, "incoming":oid(12), "candidate":oid(12), "generated":false, "resolutions":[]});
        let check = |selection: Value| {
            let middle = changed(request(3, "LandingRequested", 12, 2), |v| {
                v["origin"] = Value::Null;
                v["data"]["before"] = json!(oid(10));
                v["integration"] = selection;
            });
            reduce(13, vec![start(), request(2, "CommitPrepared", 11, 1), middle,
                answer(4, "CommitLanded", 3, 12), request(5, "CommitPrepared", 13, 3)])
        };
        assert_eq!(check(incoming.clone()).origins[0].after, Some(oid(2)));
        for (key, value) in [("version", json!(99)), ("candidate", json!(oid(11))),
                              ("generated", json!(true)), ("resolutions", json!([oid(12)]))] {
            let mut bad = incoming.clone();
            bad[key] = value;
            let report = check(bad);
            assert!(report.gaps.contains("previous-boundary-interrupted"), "{key}");
            assert!(matches!(report.origins[0].window, Window::Withheld));
        }
    }
}
