//! Exact review ranges. Read only commit IDs and ordered parent IDs.
use super::{full_id, git, read_git, Commit};
use std::{
    collections::{BTreeSet, HashMap, HashSet},
    io::{self, Error, ErrorKind, Read}, path::Path,
};

const NODES: usize = 16_384;
const RANGE: usize = 4096;
type Graph = HashMap<String, Commit>;

fn invalid() -> Error { Error::new(ErrorKind::InvalidData, "invalid or oversized Git ancestry") }

// Without a base, read exactly the supplied objects. With a base, require
// the entire set difference. A truncated walk cannot establish membership.
fn graph<'a>(cwd: &Path, heads: impl Iterator<Item = &'a str>, base: Option<&str>, limit: usize) -> io::Result<Graph> {
    const BYTES: u64 = 4 << 20;
    let mut cmd = git(cwd);
    // A shallow boundary is not a root. Consult the objects themselves,
    // even if an older commit graph still knows a now missing parent.
    cmd.env("GIT_SHALLOW_FILE", "").args(["-c", "core.commitGraph=false", "rev-list", "--parents"]);
    if let Some(base) = base {
        cmd.arg(format!("--max-count={}", limit + 1)).args(heads).arg(format!("^{base}"));
    } else {
        cmd.args(["--no-walk=unsorted", "--ignore-missing"]).args(heads);
    }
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
/// the head's ancestry and exhausted budgets give None for affected pairs.
pub fn ranges(cwd: &Path, pairs: &[(&str, &str)]) -> io::Result<Vec<Option<Vec<Commit>>>> {
    if pairs.len() > 256 { return Err(invalid()); }
    let mut results = vec![None; pairs.len()];
    let mut pending: Vec<_> = (0..pairs.len()).filter(|&i| {
        let (base, head) = pairs[i];
        full_id(base) && base.len() == head.len() && full_id(head)
    }).collect();
    if pending.is_empty() { return Ok(results); }
    let ends = pending.iter().flat_map(|&i| [pairs[i].0, pairs[i].1]).collect::<BTreeSet<_>>();
    let mut known = graph(cwd, ends.into_iter(), None, NODES)?;
    pending.retain(|&i| known.contains_key(pairs[i].0) && known.contains_key(pairs[i].1));
    let mut room = NODES;
    let mut keep = |i: usize, commits: Vec<Commit>| {
        if let Some(left) = room.checked_sub(commits.len()) {
            results[i] = Some(commits);
            room = left;
        }
    };
    // Adjacent handoffs often already name every commit. Fetch short
    // gaps in batches, sharing each newly loaded parent across all pairs.
    for round in 0..=8 {
        let mut frontier = BTreeSet::new();
        pending.retain(|&i| {
            let (base, head) = pairs[i];
            let Some(found) = ordered(&known, base, head, Some(&mut frontier)) else { return true; };
            keep(i, found);
            false
        });
        if round == 8 || frontier.is_empty() { break; }
        let more = graph(cwd, frontier.iter().map(String::as_str), None, NODES - known.len())?;
        if more.is_empty() { break; }
        known.extend(more);
    }
    // Longer histories and branches forked before the base. Ranges with
    // the same base can share the subtraction without changing any result.
    let mut budget = NODES - known.len();
    for _ in 0..32 {
        let Some(&first) = pending.first() else { break; };
        if budget == 0 { break; }
        let base = pairs[first].0;
        let mut group = Vec::new();
        pending.retain(|&i| {
            if pairs[i].0 != base { return true; }
            group.push(i);
            false
        });
        let limit = budget.min(group.len() * RANGE);
        let heads = group.iter().map(|&i| pairs[i].1);
        match graph(cwd, heads, Some(base), limit) {
            Ok(exact) => {
                budget -= exact.len();
                for i in group {
                    if let Some(found) = ordered(&exact, base, pairs[i].1, None) { keep(i, found); }
                }
            }
            Err(_) => budget -= limit,
        }
    }
    Ok(results)
}
