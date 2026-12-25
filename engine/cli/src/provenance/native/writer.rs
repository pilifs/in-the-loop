//! A guarded writer can replace a private line. Only a direct mapping at
//! an authorized transition is evidence. Never inspect inventories, file
//! contents or the messages of the replaced commits.
use crate::Result;
use itl_adapters::git;
use itl_standard::Oid;
use serde::Deserialize;
use serde_json::{json, Value};
use std::{collections::{BTreeMap, BTreeSet}, path::Path};

const WRITER: &str = "itl-commit-writer/v1";
const GUARDED: &str = "itl-guarded-writer-barrier/v1";
const INVALID: &str = "unverified writer replacement";

#[derive(Deserialize)]
struct Barrier {
    schema: String, kind: String, version: u32, generation: u64, mode: String,
    repository: String, tip: Oid, journal: Oid,
    #[serde(default)]
    excluded: Vec<Oid>,
    #[serde(default)]
    replacements: Vec<Oid>,
}

#[derive(Deserialize)]
struct Descriptor {
    schema: String, kind: String, repository: String, line: String,
    previous: Option<Oid>, before: Option<Oid>, after: Oid,
    first: Option<Oid>, base: Option<Oid>, outgoing: Option<usize>,
    #[serde(default)]
    mapping: BTreeMap<String, String>,
}

// Check the same domain as held_line.build: the first commit and every
// descendant in base..before. Preserve each unchanged side of every merge.
fn verify(root: &Path, d: &Descriptor) -> Result<()> {
    let base = d.base.as_ref().ok_or(INVALID)?.to_string();
    let before = d.before.as_ref().ok_or(INVALID)?.to_string();
    let first = d.first.as_ref().ok_or(INVALID)?.to_string();
    let after = d.after.to_string();
    let mut ranges = git::ranges(root, &[(&base, &before), (&base, &after)])?.into_iter();
    let old = ranges.next().flatten().ok_or(INVALID)?;
    let new = ranges.next().flatten().ok_or(INVALID)?;
    if old.len() != new.len() || d.outgoing != Some(old.len()) { return Err(INVALID.into()); }
    let mut rebuilt: BTreeMap<_,_> = new.into_iter().map(|c| (c.id, c.parents)).collect();
    if rebuilt.contains_key(&first) { return Err(INVALID.into()); }
    let mut changed = 0;
    let translate = |id: String| d.mapping.get(&id).cloned().unwrap_or(id);
    for commit in old {
        let included = commit.id == first || commit.parents.iter().any(|id| d.mapping.contains_key(id));
        if included != d.mapping.contains_key(&commit.id) || commit.id == first && commit.parents.len() != 1 {
            return Err(INVALID.into());
        }
        changed += usize::from(included);
        let id = translate(commit.id.clone());
        let parents = commit.parents.into_iter().map(translate).collect::<Vec<_>>();
        if included && id == commit.id || rebuilt.remove(&id).ok_or(INVALID)? != parents {
            return Err(INVALID.into());
        }
    }
    if changed != d.mapping.len() || !rebuilt.is_empty() { return Err(INVALID.into()); }
    Ok(())
}

pub(in crate::provenance) fn replacements(root: &Path, commit: &Oid, descriptor: Option<&str>,
    predecessors: &mut Vec<Value>) -> Result<Option<String>> {
    let refs = git::writer_refs(root)?;
    let Some(control) = refs.get("control") else { return Ok(None); };
    if descriptor.is_none() || descriptor != refs.get("journal").map(String::as_str) { return Err(INVALID.into()); }
    let (rows, older) = git::landing_suffix(root, control, None)?;
    if older.is_some() { return Err(INVALID.into()); }
    let controls = rows.iter().rev().map(|row| serde_json::from_str::<Barrier>(&row.text))
        .collect::<std::result::Result<Vec<_>, _>>()?;
    let latest = controls.last().ok_or(INVALID)?;
    if latest.repository.len() > 256 || !latest.repository.as_bytes().first().is_some_and(u8::is_ascii_alphanumeric)
        || !latest.repository.bytes().all(|b| b.is_ascii_alphanumeric() || b"._:/-".contains(&b)) {
        return Err(INVALID.into());
    }
    let mut transitions = Vec::new();
    for (offset, b) in controls.iter().enumerate() {
        let n = b.replacements.len();
        if b.kind != "WriterBarrier" || b.version != 1 || b.generation != offset as u64 + 1
            || !matches!(b.mode.as_str(), "paused" | "active") || b.repository != latest.repository
            || b.schema != (if n == 0 { WRITER } else { GUARDED }) || n != b.excluded.len() || n > 64
            || !latest.replacements.starts_with(&b.replacements) || !latest.excluded.starts_with(&b.excluded) {
            return Err(INVALID.into());
        }
        if n != transitions.len() {
            let prior = offset.checked_sub(1).map(|i| &controls[i]).ok_or(INVALID)?;
            if n != transitions.len() + 1 || prior.mode != "paused" || b.mode != "paused" || b.journal != b.replacements[n-1] {
                return Err(INVALID.into());
            }
            transitions.push((prior, b, &b.excluded[n-1]));
        }
    }
    if transitions.is_empty() { return Ok(Some(control.clone())); }
    let base = refs.get("base").ok_or(INVALID)?;
    let journal = refs.get("journal").ok_or(INVALID)?;
    let mut pins = BTreeSet::from([base.clone(), journal.clone(), latest.journal.to_string()]);
    for (prior, next, _) in &transitions {
        pins.extend([prior.journal.to_string(), next.journal.to_string()]);
    }
    let mut docs = BTreeMap::new();
    for row in git::landing_messages(root, &pins.into_iter().collect::<Vec<_>>())? {
        let d: Descriptor = serde_json::from_str(&row.text)?;
        if d.schema != WRITER || d.repository != latest.repository || d.line != "develop"
            || !matches!(d.kind.as_str(), "WriterInitialized" | "CommitLanded" | "SubmissionSatisfied" | "LineReplaced") {
            return Err(INVALID.into());
        }
        docs.insert(row.id, d);
    }
    let initial = &docs[base];
    if initial.kind != "WriterInitialized" || initial.previous.is_some() || initial.before.is_some()
        || docs[&latest.journal.to_string()].after != latest.tip || refs.get("line") != Some(&docs[journal].after.to_string()) {
        return Err(INVALID.into());
    }
    let mut links = Vec::new();
    let wanted = commit.to_string();
    for (prior, next, first) in transitions {
        let record = next.journal.to_string();
        let d = &docs[&record];
        if d.kind != "LineReplaced" || d.first.as_ref() != Some(first) || d.previous.as_ref() != Some(&prior.journal)
            || d.before.as_ref() != Some(&prior.tip) || d.after != next.tip || docs[&prior.journal.to_string()].after != prior.tip
            || refs.get(&format!("retained/{record}")) != Some(&prior.tip.to_string())
            || d.mapping.get(&prior.tip.to_string()) != Some(&next.tip.to_string()) || !d.mapping.contains_key(&first.to_string()) {
            return Err(INVALID.into());
        }
        if let Some((old, _)) = d.mapping.iter().find(|(_, new)| **new == wanted) {
            verify(root, d)?;
            links.push(json!({"commit":old, "record":record, "basis":"writer-line"}));
        }
    }
    if !links.is_empty() {
        // Controls may share a journal position but cannot run backwards.
        // Match every consulted descriptor to its actual Git parent.
        if git::resolve(root, base)?.parents != [initial.after.to_string()] { return Err(INVALID.into()); }
        let chain = git::writer_chain(root, base, journal)?;
        let offsets: BTreeMap<_, _> = chain.iter().enumerate().map(|(i, id)| (id, i)).collect();
        let mut at = 0;
        for barrier in &controls {
            let next = *offsets.get(&barrier.journal.to_string()).ok_or(INVALID)?;
            if next < at { return Err(INVALID.into()); }
            at = next;
        }
        for (id, d) in &docs {
            let pos = *offsets.get(id).ok_or(INVALID)?;
            if pos > 0 && d.previous.as_ref().ok_or(INVALID)?.to_string() != chain[pos-1] {
                return Err(INVALID.into());
            }
        }
    }
    predecessors.extend(links);
    Ok(Some(control.clone()))
}
