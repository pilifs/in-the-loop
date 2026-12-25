//! Index the private record chain by object and producer. Keep only keys
//! and positions. The reducer still sees the actual Git objects, in order.
use super::{actor, conflicts, Integration, Kind, Link, Receipt, Record};
use crate::Result;
use itl_adapters::git::{self, Message};
use itl_local::provenance::{directory, index::Index};
use itl_standard::Oid;
use serde::{Deserialize, Serialize};
use std::{collections::{BTreeMap, BTreeSet, HashSet}, path::Path};

#[derive(Deserialize, Serialize)]
struct Cursor {
    first: String,
    // A required field also makes older caches without line keys rebuild.
    first_line: String,
    head: String,
    sequence: u64,
    restarted: bool,
}

type Rows = Index<Cursor>;
type Position = (u64, String);

// A producer key is a lead for the reducer. Only the reducer can verify
// journal, workspace and child identity. Include possible interruptions
// even when the earlier action could only be attributed to a process.
fn producer(rows: &mut Rows, candidate: &Oid, r: Record) -> Result<()> {
    let receipt = r.origin.and_then(|v| serde_json::from_value::<Receipt>(v).ok())
        .filter(|receipt| r.data.request.is_some() && receipt.valid(candidate));
    if let Some(receipt) = receipt {
        if let Some((client, session)) = receipt.caller.session() {
            let who = format!("{client} {session}");
            rows.put(format!("by/{who}/{candidate}"), candidate)?;
            if matches!(receipt.caller.link, Link::ObservedCall(_)) {
                rows.put(format!("maker/{candidate}/{who}"), &who)?;
            }
            if !conflicts(&r.actor, &receipt.caller) { return Ok(()); }
        }
    }
    let who = actor(&r.actor);
    let key = match who.as_str() {
        "unknown" | "agent" => "*",
        "service" | "person" => return Ok(()),
        // An agy command can identify its child alone. The receipt uses
        // the root conversation, so the comparison needs the reducer.
        name if name.starts_with("agy ") => "agy",
        name => name,
    };
    rows.put(format!("by/{key}/{candidate}"), candidate)
}

fn add(rows: &mut Rows, position: Position, mut row: Record) -> Result<()> {
    use Kind::*;
    let (seq, id) = &position;
    let mut commits = BTreeSet::new();
    let candidate = row.data.candidate.clone();
    commits.extend(candidate.iter().cloned());
    if let (CommitLanded, Some(line)) = (row.kind, &row.data.line) {
        commits.insert(line.clone());
        rows.put(format!("line/{line}"), &true)?;
    }
    if let Some(i) = row.integration.take().and_then(|v| serde_json::from_value::<Integration>(v).ok()) {
        for input in std::iter::once(i.incoming).chain(i.resolutions) {
            if let Some(c) = &candidate { rows.put(format!("select/{input}/{c}"), c)?; }
            else { commits.insert(input); }
        }
    }
    if matches!(row.kind, CommitPrepared | LandingRequested) {
        if let Some(c) = candidate {
            rows.put(format!("request/{id}"), &c)?;
            producer(rows, &c, row)?;
        }
    } else {
        // A request may have been in an earlier batch. Its actual input
        // ID, not just the submission name, leads back to the candidate.
        for input in row.inputs {
            commits.extend(rows.get::<Oid>(&format!("request/{input}"))?);
        }
    }
    for commit in commits { rows.put(format!("commit/{commit}/{seq:020}"), &position)?; }
    Ok(())
}

fn advance(root: &Path, head: &str, rows: &mut Rows) -> Result<()> {
    let after = rows.cursor.as_ref().map(|c| c.head.as_str());
    if after == Some(head) { return Ok(()); }
    // Bound the work even on first use or a rebuild. The normal suffix
    // ends exactly at the already indexed head, without visiting its past.
    let mut from = head.to_owned();
    let mut suffix = Vec::new();
    let mut bytes = 0;
    loop {
        let (page, parent) = git::landing_suffix(root, &from, after)?;
        bytes += page.iter().map(|m| m.text.len()).sum::<usize>();
        suffix.extend(page);
        if bytes > 128 << 20 || suffix.len() > 131_072 { return Err("writer history exceeds rebuild budget".into()); }
        if parent.as_deref() == after { break; }
        from = parent.ok_or("missing writer predecessor")?;
    }
    let mut cursor = rows.cursor.take();
    for msg in suffix.into_iter().rev() {
        let row: Record = serde_json::from_str(&msg.text)?;
        if row.schema != "itl-landing-record/v1" || row.version != 1 { return Err("unsupported writer history".into()); }
        if row.kind == Kind::LandingRecordStarted {
            let restarted = cursor.is_some();
            if restarted { rows.clear()?; }
            let first_line = row.data.line.map(|id| id.to_string()).unwrap_or_default();
            cursor = Some(Cursor { first: msg.id.clone(), first_line, head: msg.id, sequence: 0, restarted });
        } else {
            let at = cursor.as_mut().ok_or("missing writer start")?;
            at.sequence = at.sequence.checked_add(1).ok_or("writer sequence overflow")?;
            at.head.clone_from(&msg.id);
            add(rows, (at.sequence, msg.id), row)?;
        }
    }
    rows.commit(cursor.ok_or("missing writer cursor")?)
}

fn select(root: &Path, rows: &Rows, wanted: &HashSet<&str>, windows: bool) -> Result<(Vec<Message>, bool)> {
    let cursor = rows.cursor.as_ref().ok_or("missing writer cursor")?;
    let mut commits = BTreeSet::new();
    let mut producers = BTreeSet::new();
    for id in wanted {
        commits.insert(Oid::try_from(id.to_string())?);
        if windows {
            commits.extend(rows.prefix::<Oid>(&format!("select/{id}/"))?);
            producers.extend(rows.prefix::<String>(&format!("maker/{id}/"))?);
        }
    }
    if !producers.is_empty() {
        producers.insert("*".to_owned());
        if producers.iter().any(|p| p.starts_with("agy ")) { producers.insert("agy".to_owned()); }
        for producer in producers { commits.extend(rows.prefix::<Oid>(&format!("by/{producer}/"))?); }
    }
    // Include both ends so an empty result still reports the exact head
    // and whether the generation began after a discontinuity.
    let mut selected = BTreeMap::from([(0, cursor.first.clone()), (cursor.sequence, cursor.head.clone())]);
    for commit in commits {
        selected.extend(rows.prefix::<Position>(&format!("commit/{commit}/"))?);
        if selected.len() > 4096 { return Err("too many writer matches".into()); }
    }
    let ids: Vec<_> = selected.into_values().rev().collect();
    Ok((git::landing_messages(root, &ids)?, cursor.restarted))
}

fn indexed(root: &Path, head: &str, wanted: &HashSet<&str>, windows: bool) -> Result<(Vec<Message>, bool)> {
    let mut rows = Rows::open(&directory(root, true)?, "writer-v1")?;
    if rows.cursor.is_some() {
        match advance(root, head, &mut rows) {
            Ok(()) => match select(root, &rows, wanted, windows) {
                // Repeating an over-budget selection after a rebuild buys
                // nothing. Only damaged rows justify a second pass here.
                Err(e) if matches!(e.downcast_ref::<itl_local::work::Trouble>(),
                    Some(itl_local::work::Trouble::Rows(_))) => {}
                result => return result,
            },
            Err(_) => {} // A rewind or fork can invalidate the checkpoint.
        }
        rows.clear()?;
    }
    advance(root, head, &mut rows)?;
    select(root, &rows, wanted, windows)
}

pub(super) fn read(root: &Path, wanted: &HashSet<&str>, windows: bool) -> Result<(Vec<Message>, bool)> {
    let Some(head) = git::landing_head(root)? else { return Ok((vec![], false)); };
    at(root, &head, wanted, windows)
}

/// Reuse the report's original pin when a new source names a contributing commit.
pub(super) fn at(root: &Path, head: &str, wanted: &HashSet<&str>, windows: bool) -> Result<(Vec<Message>, bool)> {
    if let Ok(records) = indexed(root, head, wanted, windows) { return Ok(records); }
    // A busy or unavailable cache still permits a bounded, direct view.
    // Never advance the pin or fall back to a stale checkpoint here.
    let (records, older) = git::landing_suffix(root, head, None)?;
    Ok((records, older.is_some()))
}

/// Match exact line positions only in the generation selected by this
/// report. Do not walk through a previous landing to find a review.
pub(super) fn boundaries<'a>(root: &Path, head: &str, ids: impl Iterator<Item=&'a String>) -> Result<BTreeSet<String>> {
    let rows = Rows::open(&directory(root, true)?, "writer-v1")?;
    let cursor = rows.cursor.as_ref().filter(|c| c.head == head).ok_or("writer pin unavailable")?;
    let mut stops = BTreeSet::from([cursor.first_line.clone()]);
    for id in ids {
        if rows.get::<bool>(&format!("line/{id}"))? == Some(true) { stops.insert(id.clone()); }
    }
    Ok(stops)
}
