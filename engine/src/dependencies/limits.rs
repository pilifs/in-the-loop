//! Optimize joint work under a hard cap. Pay once for a shared consequence
//! of several edits or a shared prerequisite of several outcomes.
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
    ZeroPrice,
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

        let prices = vec![1; request.claims.len()];
        let answer = solve(rows, &prices, u64::from(request.limit), |i| request.groups[i].len() as u32)?;
        let curve = answer.curve.into_iter().map(|(cost, value)| (cost as u32, value)).collect();
        Ok(Answer { selected: answer.selected, curve })
    }
}

/// Exact improvement points for outcomes that each need a fixed set of
/// purchases. A shared purchase has one price however many outcomes use it.
#[derive(Debug, Eq, PartialEq, serde::Serialize)]
pub struct Allocation {
    /// Positions of the funded outcomes in increasing order.
    pub selected: Vec<u32>,
    /// (total price, number of outcomes) including the zero-spend point.
    /// The last point maximizes support, breaking ties by lower cost.
    pub curve: Vec<(u64, u32)>,
}

/// Every row is one outcome. It requires ALL its listed purchase IDs.
/// A repeated ID costs nothing extra. No fractional or speculative credit.
/// Return a limit error instead of a partial curve on a hard instance.
pub fn fund(requirements: &[Vec<u32>], prices: &[u32], budget: u64) -> Result<Allocation, Error> {
    u32::try_from(requirements.len()).map_err(|_| Error::ReachLimit)?;
    u32::try_from(prices.len()).map_err(|_| Error::ReachLimit)?;
    if prices.contains(&0) { return Err(Error::ZeroPrice); }
    let mut remaining = 2_000_000usize;
    let mut rows = Vec::with_capacity(requirements.len());
    for row in requirements {
        remaining = remaining.checked_sub(row.len()).ok_or(Error::ReachLimit)?;
        if let Some(&id) = row.iter().find(|&&id| id as usize >= prices.len()) {
            return Err(Error::Graph(super::Error::Unknown(id)));
        }
        let mut row = row.clone();
        row.sort_unstable();
        row.dedup();
        rows.push(row);
    }
    solve(rows, prices, budget, |_| 1)
}

fn solve(
    rows: Vec<Vec<u32>>, prices: &[u32], limit: u64, value: impl Fn(usize) -> u32,
) -> Result<Allocation, Error> {
    let choices = rows.into_iter().map(|row| vec![row]);
    Ok(alternatives(choices, prices, limit, value)?.0)
}

/// One outcome can have several sufficient sets of purchases. Choose at
/// most one set per outcome. The second result reconstructs the purchases
/// themselves, which can no longer be inferred from the chosen outcomes.
/// Callers supply sorted sets and bound total benefit and price count by u32.
pub(super) fn alternatives(
    choices: impl Iterator<Item = Vec<Vec<u32>>>, prices: &[u32], limit: u64,
    value: impl Fn(usize) -> u32,
) -> Result<(Allocation, Vec<u32>), Error> {
    let charge = |id: u32| u64::from(prices[id as usize]);
    // With positive values all outcomes with identical alternatives
    // travel together. Keep their positions for reconstruction.
    let mut blocks = BTreeMap::<Vec<Vec<u32>>, Vec<u32>>::new();
    for (i, mut menu) in choices.enumerate() {
        menu.retain(|row| row.iter().copied().map(charge).sum::<u64>() <= limit);
        if !menu.is_empty() {
            blocks.entry(menu).or_default().push(i as u32);
        }
    }
    let weight = |ids: &[u32]| ids.iter().map(|&k| value(k as usize)).sum::<u32>();
    // Singletons are now disjoint. With one price take the highest
    // values first. With one value take the cheapest items first.
    let paid = blocks.iter().filter(|(menu, _)| !menu[0].is_empty());
    fn uniform<T: Eq>(mut items: impl Iterator<Item = T>) -> bool {
        items.next().is_none_or(|first| items.all(|item| item == first))
    }
    let mut purchases = Vec::new();
    if blocks.keys().all(|menu| menu.len() == 1 && menu[0].len() <= 1)
        && (uniform(paid.clone().map(|(menu, _)| charge(menu[0][0])))
            || uniform(paid.map(|(_, ids)| weight(ids))))
    {
        let mut selected = blocks.remove(&vec![vec![]]).unwrap_or_default();
        let mut benefit = weight(&selected);
        let mut curve = vec![(0, benefit)];
        let mut paid = blocks.into_iter().map(|(menu, ids)| {
            let k = menu[0][0];
            (charge(k), weight(&ids), k, ids)
        }).collect::<Vec<_>>();
        paid.sort_by_key(|&(cost, n, ..)| (cost, std::cmp::Reverse(n)));
        let mut spent = 0;
        for (price, value, k, ids) in paid {
            spent += price;
            if spent > limit { break; }
            benefit += value;
            curve.push((spent, benefit));
            selected.extend(ids);
            purchases.push(k);
        }
        selected.sort_unstable();
        return Ok((Allocation { selected, curve }, purchases));
    }
    let blocks = blocks.into_iter().collect::<Vec<_>>();
    let mut last = vec![0; prices.len()];
    for (i, (menu, _)) in blocks.iter().enumerate() {
        for &k in menu.iter().flatten() { last[k as usize] = i; }
    }
    // Once a cost can no longer recur only its contribution to
    // spent matters. For equal (spent, still relevant hits), all
    // continuations have identical costs. Keep the largest benefit.
    let mut states = BTreeMap::from([((0u64, Vec::<u32>::new()), (0u32, None))]);
    let mut links = Vec::new();
    let mut visits = 200_000usize;
    let mut work = 8_000_000usize;
    for (i, (menu, ids)) in blocks.iter().enumerate() {
        let benefit = weight(ids);
        let mut next = BTreeMap::new();
        visits = visits.checked_sub(states.len().saturating_mul(menu.len())).ok_or(Error::SearchLimit)?;
        for ((spent, live), (value, tail)) in states {
            let keep = |k: &u32| last[*k as usize] > i;
            let skipped = (spent, live.iter().copied().filter(keep).collect::<Vec<_>>());
            if next.get(&skipped).is_none_or(|&(best, _)| best < value) {
                next.insert(skipped, (value, tail));
            }
            for (option, row) in menu.iter().enumerate() {
                work = work.checked_sub(live.len()).and_then(|n| n.checked_sub(row.len()))
                    .ok_or(Error::SearchLimit)?;
                let cost = spent + row.iter().filter(|id| live.binary_search(id).is_err())
                    .copied().map(charge).sum::<u64>();
                if cost > limit { continue; }
                let mut hits = live.clone();
                hits.extend_from_slice(row);
                hits.sort_unstable();
                hits.dedup();
                hits.retain(keep);
                let taken = (cost, hits);
                if next.get(&taken).is_none_or(|&(best, _)| best < value + benefit) {
                    links.push((i, option, tail));
                    next.insert(taken, (value + benefit, Some(links.len() - 1)));
                }
            }
        }
        // For the same remaining purchases a higher spend must also
        // give a higher value. The map visits entries in spend order.
        let mut best = BTreeMap::new();
        next.retain(|(_, live), (value, _)| {
            if best.get(live).is_some_and(|v| *v >= *value) { return false; }
            best.insert(live.clone(), *value);
            true
        });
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
        let (block, option, prior) = links[link];
        purchases.extend_from_slice(&blocks[block].0[option]);
        selected.extend_from_slice(&blocks[block].1);
        path = prior;
    }
    selected.sort_unstable();
    purchases.sort_unstable();
    purchases.dedup();
    Ok((Allocation { selected, curve }, purchases))
}
