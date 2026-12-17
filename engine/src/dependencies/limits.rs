//! Choose whole groups of edits under a hard cap on reopened claims.
//! The same claim may be reached by several groups. Its cost is one.
//! This can select points no linear price supports (see super::closure).
use super::Graph;
use std::collections::BTreeMap;

#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    /// Disjoint sets of changed observations. The value of a group is its size.
    pub groups: Vec<Vec<u32>>,
    /// Each claim has a position and a list of evidence and context roots.
    pub claims: Vec<Vec<u32>>,
    pub limit: u32,
}

#[derive(Debug, Eq, PartialEq, serde::Serialize)]
pub struct Answer {
    /// Positions of selected groups in request order.
    pub selected: Vec<u32>,
    /// (distinct claims reopened, edits retained). Each point improves on
    /// every cheaper option. The final point describes the selection.
    pub curve: Vec<(u32, u32)>,
}

#[derive(Debug, Eq, PartialEq)]
pub enum Error {
    Graph(super::Error),
    EmptyGroup,
    Repeated(u32),
    ReachLimit,
    SearchLimit,
}

impl Graph {
    pub fn under_limit(&self, request: &Request) -> Result<Answer, Error> {
        let mut used = vec![false; self.order.len()];
        for group in &request.groups {
            if group.is_empty() { return Err(Error::EmptyGroup); }
            for &id in group {
                let seen = used.get_mut(id as usize).ok_or(Error::Graph(super::Error::Unknown(id)))?;
                if std::mem::replace(seen, true) { return Err(Error::Repeated(id)); }
            }
        }
        // A group over the cap is already infeasible on its own. Never
        // materialize an unbounded group-by-claim table for a dense graph.
        let mut remaining = 2_000_000usize;
        let mut rows = vec![vec![]; request.groups.len()];
        self.sweep(&request.groups, &request.claims, |i, id| {
            remaining = remaining.checked_sub(1).ok_or(super::Error::TooLarge)?;
            let row = &mut rows[i as usize];
            if row.len() <= request.limit as usize {
                row.push(id);
            }
            Ok(())
        }).map_err(|e| if remaining == 0 { Error::ReachLimit } else { Error::Graph(e) })?;

        // Positive values make identical footprints inseparable in an
        // optimum. Preserve the original group positions for reconstruction.
        let mut blocks = BTreeMap::<Vec<u32>, Vec<u32>>::new();
        for (i, row) in rows.into_iter().enumerate() {
            if row.len() <= request.limit as usize {
                blocks.entry(row).or_default().push(i as u32);
            }
        }
        let weight = |ids: &[u32]| ids.iter().map(|&k| request.groups[k as usize].len() as u32).sum::<u32>();
        // After merging, singleton footprints are disjoint. Pick the most
        // valuable claims first instead of enumerating every count state.
        if blocks.keys().all(|row| row.len() <= 1) {
            let mut selected = blocks.remove(&Vec::new()).unwrap_or_default();
            let mut benefit = weight(&selected);
            let mut curve = vec![(0, benefit)];
            let mut paid = blocks.into_values().map(|ids| (weight(&ids), ids)).collect::<Vec<_>>();
            paid.sort_by_key(|(n, _)| std::cmp::Reverse(*n));
            for (value, ids) in paid.into_iter().take(request.limit as usize) {
                benefit += value;
                curve.push((curve.len() as u32, benefit));
                selected.extend(ids);
            }
            selected.sort_unstable();
            return Ok(Answer { selected, curve });
        }
        let blocks = blocks.into_iter().collect::<Vec<_>>();
        let mut last = vec![0; request.claims.len()];
        for (i, (row, _)) in blocks.iter().enumerate() {
            for &k in row { last[k as usize] = i; }
        }
        // Once a claim can no longer recur only its contribution to
        // spent matters. For equal (spent, still relevant hits), all
        // continuations have identical costs. Keep the largest benefit.
        let mut states = BTreeMap::from([((0u32, Vec::<u32>::new()), (0u32, None))]);
        let mut links = Vec::new();
        let mut visits = 200_000usize;
        let mut work = 8_000_000usize;
        for (i, (row, ids)) in blocks.iter().enumerate() {
            let benefit = weight(ids);
            let mut next = BTreeMap::new();
            visits = visits.checked_sub(states.len()).ok_or(Error::SearchLimit)?;
            for ((spent, live), (value, tail)) in states {
                work = work.checked_sub(live.len()).and_then(|n| n.checked_sub(row.len()))
                    .ok_or(Error::SearchLimit)?;
                let keep = |k: &u32| last[*k as usize] > i;
                let skipped = (spent, live.iter().copied().filter(keep).collect::<Vec<_>>());
                if next.get(&skipped).is_none_or(|&(best, _)| best < value) {
                    next.insert(skipped, (value, tail));
                }
                let mut hits = live.clone();
                hits.extend_from_slice(row);
                hits.sort_unstable();
                hits.dedup();
                let cost = spent + (hits.len() - live.len()) as u32;
                if cost > request.limit { continue; }
                hits.retain(keep);
                let taken = (cost, hits);
                if next.get(&taken).is_none_or(|&(best, _)| best < value + benefit) {
                    links.push((i, tail));
                    next.insert(taken, (value + benefit, Some(links.len() - 1)));
                }
            }
            states = next;
        }
        let mut curve = Vec::new();
        let mut path = None;
        for ((spent, live), (value, tail)) in states {
            debug_assert!(live.is_empty());
            if curve.last().is_none_or(|&(_, best)| best < value) {
                curve.push((spent, value));
                path = tail;
            }
        }
        let mut selected = Vec::new();
        while let Some(link) = path {
            let (block, prior) = links[link];
            selected.extend_from_slice(&blocks[block].1);
            path = prior;
        }
        selected.sort_unstable();
        Ok(Answer { selected, curve })
    }
}
