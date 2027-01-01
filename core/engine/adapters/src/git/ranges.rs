//! Exact review ranges. Read only commit IDs and ordered parent IDs.
use super::{full_id, git, read_git, Commit};
use std::{
    collections::{BTreeMap, BTreeSet, HashMap, HashSet},
    io::{self, Error, ErrorKind, Read}, path::Path,
};

const NODES: usize = 16_384;
const RANGE: usize = 4096;
type Graph = HashMap<String, Commit>;

fn invalid() -> Error { Error::new(ErrorKind::InvalidData, "invalid or oversized Git ancestry") }
fn batch_limit() -> Error { Error::new(ErrorKind::InvalidData, "Git ancestry batch too large, ask for fewer ranges") }

// Without a base, read exactly the supplied objects. With a base, require
// the entire set difference. A truncated walk cannot establish membership.
fn graph<'a>(cwd: &Path, heads: impl Iterator<Item = &'a str>, base: Option<&str>, limit: usize) -> io::Result<Graph> {
    let mut cmd = git(cwd);
    // A shallow boundary is not a root. Consult the objects themselves,
    // even if an older commit graph still knows a now missing parent.
    cmd.env("GIT_SHALLOW_FILE", "").args(["-c", "core.commitGraph=false", "rev-list", "--parents"]);
    if let Some(base) = base {
        cmd.arg(format!("--max-count={}", limit + 1)).args(heads).arg(format!("^{base}"));
    } else {
        cmd.args(["--no-walk=unsorted", "--ignore-missing"]).args(heads);
    }
    read(cmd, limit)
}

/// Resolve full local commit names in one bounded call. No aliases, tag
/// peeling, missing objects or abbreviated IDs are accepted.
pub fn objects(cwd: &Path, ids: &[&str]) -> io::Result<Vec<Commit>> {
    if ids.is_empty() { return Ok(vec![]); }
    if ids.len() > RANGE || !ids.iter().all(|s| full_id(s)) { return Err(invalid()); }
    let mut found = graph(cwd, ids.iter().copied(), None, ids.len())?;
    ids.iter().map(|id| found.remove(*id).ok_or_else(invalid)).collect()
}

/// A bounded set of leads for earlier reports. Exclude the entire history
/// behind each landed tip, even when a second parent leads back into it.
/// Only ranges() can prove that a report covers the selected object.
pub fn outside(cwd: &Path, head: &str, landed: &BTreeSet<String>) -> io::Result<Vec<Commit>> {
    if !full_id(head) || landed.len() > 256 || !landed.iter().all(|id| full_id(id) && id.len() == head.len()) {
        return Err(invalid());
    }
    let mut cmd = git(cwd);
    cmd.env("GIT_SHALLOW_FILE", "").args(["-c","core.commitGraph=false","rev-list","--parents","--max-count=128",head]);
    cmd.args(landed.iter().map(|id| format!("^{id}")));
    let mut records = read(cmd, 128)?.into_values().collect::<Vec<_>>();
    records.sort_by(|a,b| a.id.cmp(&b.id));
    Ok(records)
}

fn read(mut cmd: std::process::Command, limit: usize) -> io::Result<Graph> {
    const BYTES: u64 = 4 << 20;
    let raw = read_git(cmd.arg("--"), |child| {
        let mut raw = Vec::new();
        child.stdout.take().unwrap().take(BYTES + 1).read_to_end(&mut raw)?;
        if raw.len() as u64 > BYTES { return Err(invalid()); }
        Ok(raw)
    })?;
    let mut graph = Graph::new();
    for line in std::str::from_utf8(&raw).map_err(|_| invalid())?.lines() {
        let mut fields = line.split(' ');
        let id = fields.next().ok_or_else(invalid)?;
        if !full_id(id) || graph.len() == limit { return Err(invalid()); }
        let mut parents = Vec::new();
        for parent in fields {
            if !full_id(parent) || id.len() != parent.len() || parents.len() == 32 { return Err(invalid()); }
            parents.push(parent.to_owned());
        }
        let commit = Commit { id: id.to_owned(), parents };
        if graph.insert(id.to_owned(), commit).is_some() { return Err(invalid()); }
    }
    Ok(graph)
}

// A missing parent or an oversized walk makes Git's combined answer
// unusable. Split only that batch and keep the complete answers on both
// sides. Count failed queries too, independently of how many rows fit.
fn batches<T>(items: &[T], left: &mut usize, mut read: impl FnMut(&[T]) -> io::Result<Graph>,
              mut accept: impl FnMut(&[T], Graph) -> io::Result<()>) -> io::Result<()> {
    let mut pending = vec![items];
    while let Some(group) = pending.pop() {
        *left = left.checked_sub(1).ok_or_else(batch_limit)?;
        match read(group) {
            Ok(found) => accept(group, found)?,
            Err(e) if e.raw_os_error().is_some() || !matches!(e.kind(), ErrorKind::InvalidData | ErrorKind::NotFound) => return Err(e),
            Err(_) if group.len() > 1 => {
                let (first, last) = group.split_at(group.len() / 2);
                pending.extend([last, first]);
            }
            Err(_) => {} // This range alone cannot be verified.
        }
    }
    Ok(())
}

fn extend(cwd: &Path, known: &mut Graph, ids: &[&str], left: &mut usize) -> io::Result<()> {
    batches(ids, left, |group| graph(cwd, group.iter().copied(), None, group.len()), |_, more| {
        if known.len() + more.len() > NODES { return Err(batch_limit()); }
        known.extend(more);
        Ok(())
    })
}

// A shared cache can settle a range only if *every* path ends at base.
// Otherwise Git must subtract the base's history. Only after that complete
// subtraction (frontier == None) may other edges leave the returned set.
fn ordered<'a>(graph: &'a Graph, base: &str, head: &'a str, frontier: Option<&mut BTreeSet<String>>) -> Option<Vec<Commit>> {
    let mut stack = vec![(head, false)];
    let mut seen = HashSet::new();
    let mut includes_base = false;
    let mut result = Vec::new();
    while let Some((id, done)) = stack.pop() {
        if id == base { includes_base = true; continue; }
        let Some(commit) = graph.get(id) else {
            if let Some(missing) = frontier {
                missing.insert(id.to_owned());
                return None;
            }
            continue;
        };
        if done { result.push(commit); continue; }
        if !seen.insert(id) { continue; }
        if seen.len() > RANGE || frontier.is_some() && commit.parents.is_empty() { return None; }
        stack.push((id, true));
        stack.extend(commit.parents.iter().rev().map(|p| (p.as_str(), false)));
    }
    includes_base.then(|| result.into_iter().cloned().collect())
}

/// Verify up to 256 (base, head) pairs of full local commit IDs. In input
/// order return all commits in base..head, parents before children. A base
/// equal to its head gives an empty range. Missing objects, a base outside
/// the head's ancestry or more than 4096 commits give None for that pair.
/// A batch exceeding 16,384 output commits or 64 Git reads returns
/// InvalidData so callers can retry smaller batches.
pub fn ranges(cwd: &Path, pairs: &[(&str, &str)]) -> io::Result<Vec<Option<Vec<Commit>>>> {
    if pairs.len() > 256 { return Err(batch_limit()); }
    let mut results = vec![None; pairs.len()];
    let mut pending: Vec<_> = (0..pairs.len()).filter(|&i| {
        let (base, head) = pairs[i];
        full_id(base) && base.len() == head.len() && full_id(head)
    }).collect();
    if pending.is_empty() { return Ok(results); }
    let ends = pending.iter().flat_map(|&i| [pairs[i].0, pairs[i].1]).collect::<BTreeSet<_>>();
    let mut known = Graph::new();
    let mut reads = 64;
    extend(cwd, &mut known, &ends.into_iter().collect::<Vec<_>>(), &mut reads)?;
    pending.retain(|&i| known.contains_key(pairs[i].0) && known.contains_key(pairs[i].1));
    let mut room = NODES;
    let mut keep = |i: usize, commits: Vec<Commit>| -> io::Result<()> {
        room = room.checked_sub(commits.len()).ok_or_else(batch_limit)?;
        results[i] = Some(commits);
        Ok(())
    };
    // Adjacent handoffs often already name every commit. Fetch short
    // gaps in batches, sharing each newly loaded parent across all pairs.
    for round in 0..=8 {
        let mut frontier = BTreeSet::new();
        for i in std::mem::take(&mut pending) {
            let (base, head) = pairs[i];
            if let Some(found) = ordered(&known, base, head, Some(&mut frontier)) {
                keep(i, found)?;
            } else { pending.push(i); }
        }
        if round == 8 || frontier.is_empty() { break; }
        let before = known.len();
        extend(cwd, &mut known, &frontier.iter().map(String::as_str).collect::<Vec<_>>(), &mut reads)?;
        if known.len() == before { break; }
    }
    // Longer histories and branches forked before the base. Ranges with
    // the same base can share the subtraction without changing any result.
    let mut by_base = BTreeMap::new();
    for i in pending { by_base.entry(pairs[i].0).or_insert_with(Vec::new).push(i); }
    for (base, indices) in by_base {
        batches(&indices, &mut reads, |group| {
            let heads = group.iter().map(|&i| pairs[i].1);
            graph(cwd, heads, Some(base), NODES.min(group.len() * RANGE))
        }, |group, exact| {
            for &i in group {
                if let Some(found) = ordered(&exact, base, pairs[i].1, None) { keep(i, found)?; }
            }
            Ok(())
        })?;
    }
    Ok(results)
}
