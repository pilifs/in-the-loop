//! Minimum cost of starting fresh at declared boundaries. Prices are
//! assigned to edges, so a second hard dependency still carries an edit.
//! Structural exposure never licenses reuse of an earlier observation.
use super::Network;
use crate::dependencies::Graph;
use serde::{Deserialize, Serialize};

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub changed: Vec<u32>,
    pub protect: Vec<u32>,
    /// (required input, consumer, price), at most one offer per consumer.
    pub costs: Vec<(u32, u32, u32)>,
}

#[derive(Debug, Eq, PartialEq, Serialize)]
pub struct Cut {
    pub cost: u64,
    pub starts: Vec<u32>,
    /// Positive flow on original edges witnesses the lower bound.
    pub flow: Vec<(u32, u32, u64)>,
}

#[derive(Debug, Eq, PartialEq, Serialize)]
pub struct Isolation {
    pub minimum: Option<Cut>,
    /// The original optimum retained an affected input without a fresh
    /// producer. If no equal-price fix exists it remains the structural cut.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub blocked: Option<Blocked>,
    /// Reach after the minimum cut, or after every offer if infeasible.
    pub exposed: Vec<u32>,
    /// One unavoidable path from an edit to a protected input.
    pub bypass: Vec<u32>,
}

#[derive(Debug, Eq, PartialEq, Serialize)]
pub struct Blocked {
    pub starts: Vec<u32>,
    pub turn: u32,
    pub input: u32,
}

#[derive(Debug, Eq, PartialEq)]
pub enum Error {
    Graph(crate::dependencies::Error),
    InvalidOffer(u32),
    InconsistentCut,
}

impl Graph {
    pub fn isolate(&self, request: &Request) -> Result<Isolation, Error> {
        self.isolate_with_producers(request, &[])
    }

    /// A fresh producer redirects its own receipt and file observations.
    /// Each (observation, producer) pair must be a hard dependency.
    pub fn isolate_with_producers(
        &self, request: &Request, producers: &[(u32, u32)],
    ) -> Result<Isolation, Error> {
        let Request { changed, protect, costs } = request;
        let n = self.order.len();
        for &k in changed.iter().chain(protect) { self.index(k).map_err(Error::Graph)?; }
        let mut prices = vec![None; n];
        let mut infinite = 1u128;
        for &(parent, turn, cost) in costs {
            self.index(parent).map_err(Error::Graph)?;
            let i = self.index(turn).map_err(Error::Graph)?;
            if cost == 0 || prices[i].replace((parent, cost)).is_some() {
                return Err(Error::InvalidOffer(turn));
            }
            infinite += u128::from(cost);
        }
        let mut removed = vec![None; n];
        let mut origin: Vec<_> = (0..n as u32).collect();
        for &(observation, producer) in producers {
            let id = self.index(observation).map_err(Error::Graph)?;
            if origin[id] != observation || observation == producer || prices[id].is_some() {
                return Err(Error::InvalidOffer(observation));
            }
            origin[id] = producer;
        }
        let mut affected = vec![false; n];
        for &k in changed { affected[k as usize] = true; }
        for (i, parents) in self.rows() {
            if origin[i] != i as u32 {
                if !parents.contains(&origin[i]) { return Err(Error::InvalidOffer(i as u32)); }
                origin[i] = origin[origin[i] as usize];
            }
            affected[i] |= parents.iter().any(|&p| affected[p as usize]);
            if let Some((old, _)) = prices[i] {
                if parents.iter().filter(|&&k| k == old).count() != 1 {
                    return Err(Error::InvalidOffer(i as u32));
                }
                removed[i] = Some(old);
            }
        }

        // A path remaining with every offer removed certifies impossibility.
        // This also handles an edit that is itself protected.
        let reach = |skip: &[Option<u32>]| {
            let mut via = vec![None; n];
            for &k in changed { via[k as usize] = Some(k); }
            for (i, parents) in self.rows() {
                if via[i].is_none() {
                    via[i] = parents.iter().copied().find(|&k| skip[i] != Some(k) && via[k as usize].is_some());
                }
            }
            let mut path = vec![];
            if let Some(&target) = protect.iter().find(|&&k| via[k as usize].is_some()) {
                let mut k = target;
                loop {
                    path.push(k);
                    let prev = via[k as usize].unwrap();
                    if prev == k { break; }
                    k = prev;
                }
                path.reverse();
            }
            let exposed = (0..n as u32).filter(|&k| via[k as usize].is_some()).collect();
            (exposed, path)
        };
        let (exposed, bypass) = reach(&removed);
        if !bypass.is_empty() {
            return Ok(Isolation { minimum: None, exposed, bypass, blocked: None });
        }

        let size = n.checked_add(2).ok_or(Error::Graph(crate::dependencies::Error::TooLarge))?;
        let (source, sink) = (n, n + 1);
        let mut position = vec![0; n];
        for (i, &id) in self.order.iter().enumerate() { position[id as usize] = i; }
        let mut graph = Network((0..size).map(|_| Vec::new()).collect());
        for (i, parents) in self.rows() {
            for &parent in parents {
                let capacity = prices[i].filter(|&(p, _)| p == parent)
                    .map_or(infinite, |(_, cost)| u128::from(cost));
                graph.add(parent as usize, i, capacity);
            }
        }
        for &k in changed { graph.add(source, k as usize, infinite); }
        for &k in protect { graph.add(k as usize, sink, infinite); }
        let mut side = graph.maximum(source, sink);
        // Every positive-price cut edge lies downstream of an edit. Thus
        // adopting these starts cannot affect inputs outside 'affected'.
        let chosen = |i: usize| !side[i] && prices[i].is_some_and(|(p, _)| side[p as usize]);
        let blocked = self.rows().filter(|&(i, _)| chosen(i)).find_map(|(i, parents)| {
            let input = *parents.iter().find(|&&k| {
                affected[k as usize] && Some(k) != removed[i] && !chosen(origin[k as usize] as usize)
            })?;
            Some(Blocked { starts: (0..n as u32).filter(|&k| chosen(k as usize)).collect(),
                           turn: i as u32, input })
        });
        if blocked.is_some() {
            // Among minimum cuts, a vertex on the sink side must bring
            // every residual predecessor with it. Start at the smallest
            // sink side (the existing optimum) and add only forced vertices.
            // If turn t is there, so is each retained input's producer via
            // hard edges. It cannot start when its priced parent is there
            // too, or it has no offer. Then t cannot start either, forcing
            // t's priced parent to join it. Wake each implication from
            // either premise. One linear pass, no enumeration of tied cuts.
            let mut waiting = vec![Vec::new(); size];
            for (t, parents) in self.rows() {
                let Some((previous, _)) = prices[t] else { continue };
                for &k in parents {
                    if k == previous || !affected[k as usize] { continue; }
                    let prior = prices[origin[k as usize] as usize].map_or(sink, |(p, _)| p as usize);
                    waiting[t].push((prior, previous as usize));
                    waiting[prior].push((t, previous as usize));
                }
            }
            let mut candidate = side.clone();
            candidate.extend([true, false]); // source, sink
            let mut todo: Vec<_> = (0..size).filter(|&k| !candidate[k]).collect();
            while let Some(k) = todo.pop() {
                let mut force = |p| {
                    if std::mem::replace(&mut candidate[p], false) { todo.push(p); }
                };
                for edge in &graph.0[k] {
                    if graph.0[edge.to][edge.reverse].room > 0 { force(edge.to); }
                }
                for &(other, p) in &waiting[k] {
                    if !candidate[other] && std::mem::replace(&mut candidate[p], false) {
                        todo.push(p);
                    }
                }
            }
            if candidate[source] { side = candidate; }
        }
        let mut cut = Cut { cost: 0, starts: vec![], flow: vec![] };
        removed.fill(None);
        for (i, &offer) in prices.iter().enumerate() {
            if let Some((parent, cost)) = offer {
                if side[parent as usize] && !side[i] {
                    cut.starts.push(i as u32);
                    cut.cost += u64::from(cost);
                    removed[i] = Some(parent);
                }
            }
            // Only original forward arcs follow the topological order.
            for edge in &graph.0[i] {
                if edge.to >= n || position[i] >= position[edge.to] { continue; }
                let reverse = &graph.0[edge.to][edge.reverse];
                if reverse.room > 0 {
                    cut.flow.push((i as u32, edge.to as u32, reverse.room as u64));
                }
            }
        }
        let (exposed, bypass) = reach(&removed);
        if !bypass.is_empty() { return Err(Error::InconsistentCut); }
        Ok(Isolation { minimum: Some(cut), exposed, bypass, blocked })
    }
}
