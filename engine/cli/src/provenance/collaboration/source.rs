//! Remember historical assignments and reports, independent of today's
//! roster. The cache only locates possible ranges. Recheck their Git objects
//! before claiming coverage, including on a warm read.
use super::{session, word, Handoff, Member};
use super::super::digest;
use crate::Result;
use itl_adapters::git;
use itl_engine::journal::{sha256_hex, Head};
use itl_local::{provenance::{directory, index::Index}, work::{Trouble, View}};
use itl_standard::Oid;
use itl_work::{Draft, Fault, Filter, Input, Reason, Shown};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::{collections::{BTreeMap, BTreeSet}, path::Path};

pub(super) type Journal<'a> = Draft<&'a View>;
const LIMIT: usize = 4096;

fn list(draft: &Journal, keys: &[(&str, &str)], after: u64) -> Result<Vec<Shown>> {
    let keys = keys.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect();
    match draft.list(&Filter { keys, after, limit: LIMIT + 1, ..Filter::default() }) {
        Err(Fault::Refused(Reason::Undeclared, _)) => Ok(vec![]),
        Err(error) => Err(Trouble::from(error).into()),
        Ok(rows) if rows.len() <= LIMIT => Ok(rows),
        Ok(_) => Err("too many pair events".into()),
    }
}

fn member(row: &Shown) -> Option<Member> {
    let e = &row.event;
    if e.kind != "PairAssigned" || e.version != 1 || e.item != format!("pairs/{}", e.id) || !e.inputs.is_empty() {
        return None;
    }
    let d = e.data.value();
    let (seat, team, round, role) = (d["seat"].as_str()?, d["team"].as_str()?, d["round"].as_str()?, d["role"].as_str()?);
    if ![seat, team, round].into_iter().all(word) || !matches!(role, "worker" | "reviewer")
        || e.id != sha256_hex(json!(["assignment", seat, team, round]).to_string().as_bytes()) { return None; }
    Some(Member { id: e.id.clone(), seq: row.seq, seat: seat.into(), team: team.into(), round: round.into(),
        role: role.into(), session: session(row)?, client: e.actor.client.clone()? })
}

fn handoff(row: &Shown, owner: &Member) -> Option<Handoff> {
    let e = &row.event;
    let d = e.data.value();
    let (state, phase) = (d["state"].as_str()?, d["phase"].as_str()?);
    if e.version != 1 || e.item != format!("pairs/{}", e.id)
        || !(digest(&e.id) || e.id.parse::<itl_standard::Id>().is_ok())
        || e.inputs != [Input::Here(owner.id.clone())] || d["member"] != owner.id
        || row.seq <= owner.seq || session(row)? != owner.session || !word(phase)
        || !matches!(state, "reviewed" | "handoff" | "working" | "testing" | "blocked" | "incomplete" | "waiting")
        || state == "reviewed" && owner.role != "reviewer" || state == "handoff" && owner.role != "worker" { return None; }
    let report = d["digest"].as_str().filter(|id| digest(id) && d["report"] == json!({"in":"pairs","id":id}));
    if matches!(state, "reviewed" | "handoff") && report.is_none() { return None; }
    let base = Oid::try_from(d["base"].as_str()?.to_owned()).ok()?.to_string();
    let head = Oid::try_from(d["revision"].as_str()?.to_owned()).ok()?.to_string();
    let call = row.recorded.call.as_ref().and_then(|call| call.id.parse().ok());
    Some(Handoff { seq: row.seq, event: e.id.clone(), phase: phase.into(), state: state.into(), base, head,
        report: report.map(str::to_owned), member: owner.clone(), call })
}

#[derive(Serialize, Deserialize)]
struct Cursor {
    head: Head,
    end: u64,
    seq: u64,
    // These may become readable when a missing Git object returns.
    missing: BTreeSet<(String, String, String)>,
}

type Rows = Index<Cursor>;

fn update(root: &Path, draft: &Journal, view: &View, index: &mut Rows) -> Result<()> {
    if let Some(pin) = &index.cursor {
        if !view.contains(&pin.head, pin.end)? { index.clear()?; }
    }
    let after = index.cursor.as_ref().map_or(0, |c| c.seq);
    let mut pending = index.cursor.as_ref().map(|c| c.missing.clone()).unwrap_or_default();
    let changes = list(draft, &[("kind","PairHandoff")], after)?;
    if changes.is_empty() && pending.is_empty() && index.cursor.is_some() { return Ok(()); }
    let mut owners = BTreeMap::new();
    for row in changes {
        let data = row.event.data.value();
        let invalid = |index: &mut Rows| -> Result<()> {
            if data["state"] == "reviewed" {
                if let Some(head) = data["revision"].as_str().filter(|id| Oid::try_from(id.to_string()).is_ok()) {
                    index.put(format!("invalid/{head}"), &true)?;
                }
            }
            Ok(())
        };
        let Some(id) = data["member"].as_str().filter(|id| digest(id)) else { invalid(index)?; continue; };
        if !owners.contains_key(id) {
            let assigned = draft.show(id).map_err(Trouble::from)?;
            owners.insert(id.to_owned(), assigned.as_ref().and_then(member));
        }
        let Some(person) = &owners[id] else { invalid(index)?; continue; };
        let closed = format!("closed/{id}");
        if data["state"] == "closed" && session(&row) == Some(person.session)
            && row.event.inputs == [Input::Here(id.to_owned())] {
            index.put(closed, &true)?;
            continue;
        }
        if index.get::<bool>(&closed)?.is_some() { invalid(index)?; continue; }
        let Some(h) = handoff(&row, person) else { invalid(index)?; continue; };
        let round = h.member.key();
        index.put(format!("round/{round}/{:020}", h.seq), &h)?;
        index.put(format!("for/{}/{round}", h.head), &round)?;
        if h.candidate() { pending.insert((h.base, h.head, round)); }
    }
    let mut missing = BTreeSet::new();
    if pending.len() > LIMIT { return Err("too many unverified pair ranges".into()); }
    let ranges = pending.into_iter().collect::<Vec<_>>();
    for batch in ranges.chunks(256) {
        let ask = batch.iter().map(|(base, head, _)| (base.as_str(), head.as_str())).collect::<Vec<_>>();
        for (range, members) in batch.iter().zip(git::ranges(root, &ask)?) {
            let Some(commits) = members else { missing.insert(range.clone()); continue; };
            let round = &range.2;
            for commit in commits {
                index.put(format!("for/{}/{round}", commit.id), round)?;
            }
        }
    }
    let head = Head { next: view.count(), sha256: view.head().into() };
    index.commit(Cursor { head, end: view.end(), seq: draft.count().map_err(Trouble::from)?, missing })
}

pub(super) fn reports(root: &Path, draft: &Journal, view: &View, journal: &str,
                      ids: &BTreeSet<String>) -> Result<(Vec<Handoff>, bool)> {
    let mut index = Index::open(&directory(root, true)?, &format!("pairs-v1-{journal}"))?;
    let read = |index: &mut Rows| -> Result<_> {
        update(root, draft, view, index)?;
        let mut rounds = BTreeSet::new();
        let mut invalid = false;
        for id in ids {
            rounds.extend(index.prefix::<String>(&format!("for/{id}/"))?);
            invalid |= index.get::<bool>(&format!("invalid/{id}"))?.is_some();
        }
        let mut reports = Vec::new();
        for key in rounds {
            reports.extend(index.prefix::<Handoff>(&format!("round/{key}/"))?);
            if reports.len() > LIMIT { return Err("too many reports for one change".into()); }
        }
        reports.sort_by_key(|h| h.seq);
        Ok((reports, invalid))
    };
    match read(&mut index) {
        Err(e) if matches!(e.downcast_ref::<Trouble>(), Some(Trouble::Rows(_))) => {
            index.clear()?;
            read(&mut index)
        }
        result => result,
    }
}

// A reviewer who supplied a fix need not have handed off a verdict yet.
pub(super) fn participants(draft: &Journal, rounds: &BTreeSet<String>) -> Result<BTreeMap<String, Member>> {
    let mut people = BTreeMap::new();
    for team in rounds.iter().filter_map(|r| r.split_once('/').map(|(team, _)| team)).collect::<BTreeSet<_>>() {
        for row in list(draft, &[("kind", "PairAssigned"), ("team", team)], 0)? {
            if let Some(person) = member(&row).filter(|p| rounds.contains(&p.key())) {
                people.insert(person.id.clone(), person);
            }
        }
    }
    Ok(people)
}

// Fetch decisions first. Walking verified local inputs backward avoids
// reading held suggestions, acknowledging deliveries or opening note files.
pub(super) fn decisions(draft: &Journal, members: &BTreeSet<String>) -> Result<Vec<Shown>> {
    let mut todo = Vec::new();
    for id in members {
        for field in ["recipient", "sender"] {
            todo.extend(list(draft, &[("kind", "PairDecision"), (field, id)], 0)?);
        }
        if todo.len() > LIMIT { return Err("too many pair decisions".into()); }
    }
    let mut seen = BTreeSet::new();
    let mut rows = BTreeMap::new();
    while let Some(row) = todo.pop() {
        let e = &row.event;
        if !seen.insert(e.id.clone()) { continue; }
        if seen.len() > LIMIT { return Err("too many advice inputs".into()); }
        if !matches!(e.kind.as_str(), "PairDecision" | "PairOffer" | "PairBoundary" | "PairAssigned" | "PairAdvice") { continue; }
        for input in &e.inputs {
            if let Input::Here(id) = input {
                if !seen.contains(id) { todo.extend(draft.show(id).map_err(Trouble::from)?); }
            }
        }
        if e.kind == "PairAssigned" {
            let close = sha256_hex(json!(["closed", e.id]).to_string().as_bytes());
            if let Some(closed) = draft.show(&close).map_err(Trouble::from)? { rows.insert(closed.seq, closed); }
        }
        rows.insert(row.seq, row);
    }
    Ok(rows.into_values().collect())
}
