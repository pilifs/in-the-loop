//! What the pair actually recorded. A reviewer reports a range, not a
//! verdict about a different object, an incoming parent or a later fix.
mod advice;
pub(crate) mod display;
mod source;
pub(super) mod since;
mod timeline;

use super::{actor, conflicts, index, Kind, Receipt, Record, Report};
use crate::{shared::sessions, Result};
use itl_adapters::{git, Commit};
use itl_local::work::View;
use itl_standard::{Id, Oid};
use itl_work::{Basis, Shown};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{collections::{BTreeMap, BTreeSet, HashSet}, path::Path};

fn word(s: &str) -> bool {
    s.len() <= 80 && s.as_bytes().first().is_some_and(u8::is_ascii_alphanumeric)
        && s.bytes().all(|b| b.is_ascii_alphanumeric() || b"_.-".contains(&b))
}

fn session(row: &Shown) -> Option<Id> {
    let who = &row.event.actor;
    if who != &row.recorded.by || who.known != Some(Basis::Session) || who.id.as_ref().is_none_or(String::is_empty) {
        return None;
    }
    let [id] = sessions(who)[..] else { return None; };
    Some(id)
}

#[derive(Clone, Deserialize, Serialize)]
struct Member {
    id: String,
    seq: u64,
    seat: String,
    team: String,
    round: String,
    role: String,
    client: String,
    session: Id,
}

impl Member {
    fn key(&self) -> String { format!("{}/{}", self.team, self.round) }
}

#[derive(Deserialize, Serialize)]
struct Handoff {
    member: Member,
    seq: u64,
    event: String,
    phase: String,
    state: String,
    base: String,
    head: String,
    call: Option<Id>,
    report: Option<String>,
}

impl Handoff {
    fn candidate(&self) -> bool {
        self.base != self.head && (self.member.role == "worker" || self.state == "reviewed")
    }

    fn review(&self) -> bool { self.member.role == "reviewer" && self.state == "reviewed" }

    fn scope(&self) -> (&str, &str) { (&self.base, &self.head) }

    fn describe(&self, journal: &str, relation: &str, reports: &[Handoff]) -> Value {
        let m = &self.member;
        let matches = |other: &&Self| other.member.team == m.team && other.member.round == m.round
            && other.phase == self.phase && other.scope() == self.scope();
        let handoffs = reports.iter().filter(matches).filter(|h| h.state == "handoff")
            .map(|h| json!({"event":h.event,"worker":h.member.seat,"seq":h.seq})).collect::<Vec<_>>();
        let start = reports.iter().rev().filter(matches).find(|h| h.seq < self.seq && h.member.id == m.id && h.state == "working");
        json!({"journal":journal, "event":self.event, "seq":self.seq, "assignment":m.id, "team":m.team, "round":m.round,
               "phase":self.phase, "reviewer":m.seat, "session":m.session, "client":m.client, "state":self.state,
               "base":self.base, "head":self.head, "relation":relation, "report_digest":self.report,
               "handoffs":handoffs, "call":self.call, "started":start.map(|h| json!({"event":h.event,"seq":h.seq,"call":h.call}))})
    }
}

#[derive(Default, Serialize)]
pub(super) struct Evidence {
    reviews: Vec<Value>,
    review_history: Vec<Value>,
    review_activity: Vec<Value>,
    changes: Vec<Value>,
    followups: Vec<Value>,
    advice: Vec<advice::Decision>,
    contributions: Vec<Value>,
    corrections: Vec<Value>,
    merges: Vec<Value>,
    #[serde(skip)]
    pub status: &'static str,
    #[serde(skip)]
    pub gaps: BTreeSet<&'static str>,
    #[serde(skip)]
    pub calls: BTreeMap<(Id, Id), String>,
    #[serde(skip)]
    pub known: bool,
}

impl Evidence {
    pub(super) fn unavailable() -> Self { Self { status: "unavailable", ..Self::default() } }
}

type Scopes<'a> = BTreeMap<(&'a str, &'a str), Vec<Commit>>;

/// Split large rounds and isolate aggregate overflows. A single
/// unavailable range must not erase a different, verifiable report.
fn check_ranges(root: &Path, pairs: &[(&str, &str)]) -> Result<Vec<Option<Vec<Commit>>>> {
    fn batch(root: &Path, pairs: &[(&str, &str)], result: &mut Vec<Option<Vec<Commit>>>, remaining: &mut usize) -> Result<()> {
        if *remaining == 0 {
            result.resize(result.len() + pairs.len(), None);
            return Ok(());
        }
        *remaining -= 1;
        match git::ranges(root, pairs) {
            Ok(rows) => result.extend(rows),
            Err(e) if e.kind() == std::io::ErrorKind::InvalidData && pairs.len() > 1 => {
                let (a, b) = pairs.split_at(pairs.len()/2);
                batch(root, a, result, remaining)?;
                batch(root, b, result, remaining)?;
            }
            Err(e) if e.kind() == std::io::ErrorKind::InvalidData => result.push(None),
            Err(e) => return Err(e.into()),
        }
        Ok(())
    }
    let mut result = vec![];
    let mut remaining = 32;
    for part in pairs.chunks(256) { batch(root, part, &mut result, &mut remaining)?; }
    Ok(result)
}

fn ranges<'a>(root: &Path, reports: &'a [Handoff]) -> Result<Scopes<'a>> {
    let pairs = reports.iter().filter(|h| h.candidate()).map(Handoff::scope).collect::<BTreeSet<_>>()
        .into_iter().collect::<Vec<_>>();
    let verified = check_ranges(root, &pairs)?;
    Ok(pairs.into_iter().zip(verified).filter_map(|(key, commits)| Some((key, commits?))).collect())
}

// Only a writer observation for this exact candidate identifies a preparer.
// Advice or a review report cannot by itself prove who contributed code.
fn contributions(root: &Path, tip: &str, commits: &BTreeSet<String>, members: &BTreeMap<String, Member>,
                 advice: &[advice::Decision]) -> Result<Vec<Value>> {
    if commits.is_empty() || members.is_empty() { return Ok(vec![]); }
    let wanted = commits.iter().map(String::as_str).collect::<HashSet<_>>();
    if wanted.len() > 4096 { return Err("too many contributions".into()); }
    let (rows, _) = index::at(root, tip, &wanted, false)?;
    let mut made = Vec::new();
    for msg in rows {
        let row: Record = serde_json::from_str(&msg.text)?;
        if row.kind == Kind::LandingRecordStarted { break; }
        if row.kind != Kind::CommitPrepared || row.data.request.is_none() { continue; }
        let Some(candidate) = row.data.candidate else { continue };
        let id = candidate.to_string();
        if !commits.contains(&id) { continue; }
        let who = actor(&row.actor);
        let mut matching = members.values().filter(|m| who == format!("{} {}", m.client, m.session));
        let Some(member) = matching.next() else { continue };
        if matching.next().is_some() { continue; }
        if let Some(raw) = row.origin {
            let Ok(receipt) = serde_json::from_value::<Receipt>(raw) else { continue };
            if !receipt.valid(&candidate) || conflicts(&row.actor, &receipt.caller) { continue; }
        }
        let accepted = advice.iter().filter_map(advice::Decision::for_changes)
            .filter(|a| a["sender_assignment"] == member.id && a["advice_revision"] == id
            && a["decision"] == "adopt" && a["decision_revision"] == id && members.get(a["recipient_assignment"].as_str()
                .unwrap_or_default()).is_some_and(|r| r.role == "worker" && r.key() == member.key()))
            .map(|a| a["event"].clone()).collect::<Vec<_>>();
        let kind = if member.role == "worker" { "worker-change" } else if accepted.is_empty() { "reviewer-change" } else { "accepted-fix" };
        made.push(json!({"commit":id, "record":msg.id, "seat":member.seat, "assignment":member.id,
            "session":member.session, "role":member.role, "kind":kind, "basis":"CommitPrepared", "decisions":accepted}));
    }
    made.reverse();
    Ok(made)
}

// A decision on a later, independently recorded preparation can point
// back to the commit discussed. Do not infer that a suggestion was fully
// implemented, or make the sender the author of the recipient's change.
fn corrections(root: &Path, facts: &Evidence, commits: &BTreeSet<String>) -> Result<Vec<Value>> {
    let mut links = BTreeMap::new();
    for decision in facts.advice.iter().filter_map(advice::Decision::for_changes) {
        let (Some(before), Some(after)) = (decision["advice_revision"].as_str(), decision["decision_revision"].as_str()) else { continue; };
        if before == after || !commits.contains(before) || !commits.contains(after)
            || !matches!(decision["decision"].as_str(), Some("adopt" | "adapt")) { continue; }
        for row in &facts.contributions {
            if row["commit"] == after && row["assignment"] == decision["recipient_assignment"] {
                links.entry((before, after)).or_insert_with(Vec::new).push((decision, row));
            }
        }
    }
    let pairs: Vec<_> = links.keys().copied().collect();
    let mut result = vec![];
    for (((before, after), matched), range) in links.into_iter().zip(check_ranges(root, &pairs)?) {
        if range.is_none() { continue; }
        let (_, row) = matched[0];
        result.push(json!({"earlier":before, "commit":after, "seat":row["seat"], "record":row["record"],
            "basis":"decision-on-descendant", "decisions":matched.iter().filter_map(|(decision,_)| decision["event"].as_str()).collect::<BTreeSet<_>>() }));
    }
    Ok(result)
}

pub(super) fn read(root: &Path, commit: &Oid, writer: Option<&Report>, draft: &source::Journal,
                   view: &View, journal: &str) -> Result<Evidence> {
    let subject = commit.to_string();
    let targets = timeline::Targets::new(root, &subject, writer);
    let (reports, invalid) = source::reports(root, draft, view, journal, &targets.lookup)?;
    let scopes = ranges(root, &reports)?;
    let mut found = Evidence::default();
    if invalid { found.gaps.insert("invalid-review"); }
    found.known = reports.iter().any(|h| h.head == subject);
    let (commits, rounds) = timeline::select(root, &targets, &reports, &scopes, journal, &mut found)?;
    let mut members = source::participants(draft, &rounds)?;
    for h in reports.iter().filter(|h| rounds.contains(&h.member.key())) {
        members.entry(h.member.id.clone()).or_insert_with(|| h.member.clone());
    }
    let ids = members.keys().cloned().collect();
    match source::decisions(draft, &ids) {
        Ok(rows) => found.advice = advice::reduce(&rows, &ids, &commits),
        Err(_) => { found.gaps.insert("advice-unavailable"); }
    }
    if let Some(tip) = writer.and_then(|w| w.record_head.as_deref()) {
        match contributions(root, tip, &commits, &members, &found.advice) {
            Ok(rows) => found.contributions = rows,
            Err(_) => { found.gaps.insert("preparations-unavailable"); }
        }
    }
    match corrections(root, &found, &commits) {
        Ok(rows) => found.corrections = rows,
        Err(_) => { found.gaps.insert("corrections-unavailable"); }
    }
    Ok(found)
}
