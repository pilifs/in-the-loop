//! Replay the delivery protocol from immutable events. A decision proves
//! consideration of a suggestion. It says nothing about edits entering Git.
use super::{session, word};
use super::super::digest;
use itl_engine::journal::sha256_hex;
use itl_standard::{Id, Oid};
use itl_work::{Input, Shown};
use serde_json::{json, Value};
use std::collections::{BTreeSet, HashMap};

// Factory names these records by the digest of compact, sorted JSON. All
// the allowed inputs are ASCII. Never use a private note as a lookup path.
fn key(value: Value) -> String { sha256_hex(value.to_string().as_bytes()) }

fn reference(data: &Value, field: &str) -> bool {
    data["digest"].as_str().is_some_and(|id| digest(id) && data[field] == json!({"in":"pairs","id":id}))
}

fn point(name: &str) -> Option<u8> {
    match name { "checkpoint" => Some(1), "handoff" => Some(2), "stop" | "start" => Some(3), _ => None }
}

// Work sorts and deduplicates inputs. The data fields carry their roles.
fn both(inputs: &[&str], first: &str, second: &str) -> bool {
    first != second && (inputs == [first, second] || inputs == [second, first])
}

struct Member<'a> {
    actor: Id,
    seat: &'a str,
    team: &'a str,
    round: &'a str,
    role: &'a str,
    closed: bool,
}

impl Member<'_> {
    fn earliest(&self, to: &Self) -> u8 {
        let editor = |role: &str| matches!(role, "worker" | "reviewer");
        if !editor(self.role) || !editor(to.role) { return 3; }
        // Factory permits same-role checkpoints too. PairAdvice checks distinct assignments and sessions.
        if self.team == to.team && self.round == to.round { 1 } else { 2 }
    }
}

struct Advice<'a> {
    seq: u64,
    data: &'a Value,
    original: String,
    deferred_from: Option<&'a str>,
    offered: Option<(&'a str, u64)>,
    consideration_only: bool,
}

// Same-role checkpoints record consideration only, even if a later preparation
// happens to match. Preserve that limit on deferral and keep it out of saved reports.
#[derive(serde::Serialize)]
#[serde(transparent)]
pub(super) struct Decision {
    row: Value,
    #[serde(skip)]
    consideration_only: bool,
}

impl Decision {
    pub(super) fn for_changes(&self) -> Option<&Value> {
        (!self.consideration_only).then_some(&self.row)
    }
}

#[derive(Default)]
struct History<'a> {
    members: HashMap<&'a str, Member<'a>>,
    boundaries: HashMap<&'a str, (&'a str, u64, u8)>,
    suggestions: HashMap<&'a str, Advice<'a>>,
    deferred: HashMap<&'a str, (&'a str, Advice<'a>)>,
    again: HashMap<String, String>,
}

impl<'a> History<'a> {
    fn apply(&mut self, row: &'a Shown, d: &'a Value, relevant: &BTreeSet<String>, revisions: &BTreeSet<String>) -> Option<Decision> {
        let event = &row.event;
        let id = event.id.as_str();
        if event.version != 1 || event.item != format!("pairs/{id}") { return None; }
        let actor = session(row)?;
        let inputs = event.inputs.iter().map(|input| match input {
            Input::Here(name) => Some(name.as_str()),
            Input::There(_) => None,
        }).collect::<Option<Vec<_>>>()?;
        let field = |name: &str| d.get(name)?.as_str();
        match event.kind.as_str() {
            "PairAssigned" => {
                let (seat, team, round, role) = (field("seat")?, field("team")?, field("round")?, field("role")?);
                if !inputs.is_empty() || ![seat, team, round].into_iter().all(word)
                    || !matches!(role, "worker" | "reviewer" | "advisor" | "actions" | "log" | "watcher")
                    || id != key(json!(["assignment", seat, team, round])) { return None; }
                self.members.entry(id).or_insert(Member { actor, seat, team, round, role, closed: false });
            }
            "PairHandoff" if field("state")? == "closed" => {
                let member = field("member")?;
                let owner = self.members.get_mut(member)?;
                if inputs == [member] && actor == owner.actor { owner.closed = true; }
            }
            "PairBoundary" => {
                let member = field("member")?;
                let owner = self.members.get(member)?;
                if digest(id) && !owner.closed && actor == owner.actor && inputs == [member] {
                    self.boundaries.insert(id, (member, row.seq, point(field("point")?)?));
                }
            }
            "PairAdvice" => {
                let (from, to, topic) = (field("sender")?, field("recipient")?, field("topic")?);
                let (sender, recipient) = (self.members.get(from)?, self.members.get(to)?);
                let earliest = field("earliest")?;
                if from == to || sender.actor == recipient.actor || recipient.closed || !word(topic)
                    || earliest == "start" || point(earliest)? < sender.earliest(recipient)
                    || !reference(d, "note") || !valid_revision(d) { return None; }
                let (original, deferred_from, consideration_only) = match inputs.as_slice() {
                    links if both(links, from, to) && actor == sender.actor && !sender.closed => {
                        let original = key(json!(["advice", d]));
                        if id != self.again.get(&original).unwrap_or(&original) { return None; }
                        (original, None, sender.role == recipient.role && earliest == "checkpoint")
                    }
                    // Deferring requeues the same suggestion under the recipient's
                    // identity. It needs a new offer at an eligible later boundary.
                    [done] if actor == recipient.actor && matches!(earliest, "handoff" | "stop") => {
                        let (parent, prior) = self.deferred.get(done)?;
                        let mut copy = prior.data.clone();
                        if id != key(json!(["defer", parent])) || point(earliest)? < point(copy["earliest"].as_str()?)? {
                            return None;
                        }
                        copy["earliest"] = d["earliest"].clone();
                        if copy != *d { return None; }
                        (prior.original.clone(), Some(*parent), prior.consideration_only)
                    }
                    _ => return None,
                };
                self.suggestions.insert(id, Advice { seq: row.seq, data: d, original, deferred_from, offered: None, consideration_only });
            }
            "PairOffer" => {
                let (advice, boundary, member) = (field("advice")?, field("boundary")?, field("member")?);
                let owner = self.members.get(member)?;
                let &(target, seq, rank) = self.boundaries.get(boundary)?;
                let pending = self.suggestions.get_mut(advice)?;
                if owner.closed || actor != owner.actor || target != member || pending.data["recipient"] != member
                    || !(pending.seq < seq && seq < row.seq) || rank < point(pending.data["earliest"].as_str()?)?
                    || !both(&inputs, advice, boundary) || id != format!("offer-{advice}") { return None; }
                pending.offered = Some((boundary, row.seq));
            }
            "PairDecision" => {
                let (from, to) = (field("sender")?, field("recipient")?);
                let (sender, recipient) = (self.members.get(from)?, self.members.get(to)?);
                let (advice, decision) = (field("advice")?, field("decision")?);
                let item = self.suggestions.get(advice)?;
                let offer = format!("offer-{advice}");
                if id != format!("decision-{advice}") || item.seq >= row.seq
                    || ["sender", "recipient", "topic"].iter().any(|k| item.data[*k] != d[*k])
                    || inputs != [if item.offered.is_some() { offer.as_str() } else { advice }] { return None; }
                if matches!(decision, "superseded" | "withdrawn") {
                    // A sender retiring a held note is never a recipient decision.
                    if actor != sender.actor || sender.closed { return None; }
                    let retired = self.suggestions.remove(advice)?;
                    self.again.insert(retired.original, key(json!(["again", advice])));
                    return None;
                }
                let (boundary, seq) = item.offered?;
                if actor != recipient.actor || recipient.closed || seq >= row.seq || !valid_revision(d)
                    || !matches!(decision, "adopt" | "adapt" | "already-handled" | "stale" | "duplicate" | "decline" | "defer")
                    || (decision == "defer" || d.get("reason").is_some() || d.get("digest").is_some()) && !reference(d, "reason") {
                    return None;
                }
                let item = self.suggestions.remove(advice)?;
                let data = item.data;
                let prior = item.deferred_from;
                let consideration_only = item.consideration_only;
                if decision == "defer" { self.deferred.insert(id, (advice, item)); }

                // A decision may cite a different revision from the suggestion.
                // Without either, only claim its relevance to the assignment.
                let (scope, revision) = match (field("revision"), data["revision"].as_str()) {
                    (None, None) if relevant.contains(to) => ("assignment", None),
                    (answer, subject) if relevant.contains(to) || relevant.contains(from) => {
                        let matched = answer.into_iter().chain(subject).find(|r| revisions.contains(*r))?;
                        ("revision", Some(matched))
                    }
                    _ => return None,
                };
                let mut output = json!({"event":id, "seq":row.seq, "decision":decision, "scope":scope, "revision":revision,
                    "sender":sender.seat, "sender_assignment":from, "recipient":recipient.seat, "recipient_assignment":to,
                    "advice":advice, "offer":offer, "boundary":boundary, "advice_revision":data["revision"], "decision_revision":d["revision"]});
                if let Some(prior) = prior { output["deferred_from"] = prior.into(); }
                return Some(Decision { row: output, consideration_only });
            }
            _ => (),
        }
        None
    }
}

fn valid_revision(data: &Value) -> bool {
    data.get("revision").is_none_or(|v| v.as_str().is_some_and(|s| Oid::try_from(s.to_owned()).is_ok()))
}

/// The caller supplies pair events in sequence order from one shared prefix.
pub(super) fn reduce(rows: &[Shown], relevant: &BTreeSet<String>, revisions: &BTreeSet<String>) -> Vec<Decision> {
    let rows: Vec<_> = rows.iter().map(|row| (row, row.event.data.value())).collect();
    let mut history = History::default();
    rows.iter().filter_map(|(row, data)| history.apply(row, data, relevant, revisions)).collect()
}
