//! Exact tradeoffs for edits with shared consequences. Selecting a vertex
//! requires all its successors. The adapter sets nonnegative benefit and
//! cost on vertices, so even a consequence with many causes is paid once.
//! Arbitrary directed graphs, including cycles, are valid.

pub mod isolation;

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    TooLarge,
    Unknown(u32),
    ZeroUnit,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Choice {
    pub benefit: u64,
    pub cost: u64,
    /// Original zero-based positions in increasing order.
    pub selected: Vec<u32>,
}

/// Immediately ABOVE the rational price benefit / cost, these positions
/// leave the optimal selection together. At equality all are still in it.
#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct Step {
    pub benefit: u64,
    pub cost: u64,
    pub removed: Vec<u32>,
}

/// Dense identities bound once, with no execution or workflow vocabulary.
pub struct Problem {
    weights: Vec<(u32, u32)>,
    implies: Vec<(u32, u32)>,
}

impl Problem {
    /// Each pair of weights is (benefit, cost). An edge (a, b) means that
    /// choosing a requires b. Repeated implications have no extra cost.
    pub fn new(weights: &[(u32, u32)], implies: &[(u32, u32)]) -> Result<Self, Error> {
        if weights.len() > u32::MAX as usize || weights.len().checked_add(2).is_none() {
            return Err(Error::TooLarge);
        }
        for &(a, b) in implies {
            for id in [a, b] {
                if id as usize >= weights.len() {
                    return Err(Error::Unknown(id));
                }
            }
        }
        Ok(Self { weights: weights.to_vec(), implies: implies.to_vec() })
    }

    /// Maximize unit * benefit - price * cost. Of tied maximizers take
    /// their union, itself optimal. Never round a price or a capacity.
    pub fn select(&self, price: u64, unit: u64) -> Result<Choice, Error> {
        if unit == 0 {
            return Err(Error::ZeroUnit);
        }
        let chosen = self.solve(price, unit);
        Ok(self.choice((0..self.weights.len() as u32).filter(|&i| chosen[i as usize])))
    }

    fn choice(&self, ids: impl Iterator<Item = u32>) -> Choice {
        let mut result = Choice { benefit: 0, cost: 0, selected: Vec::new() };
        for i in ids {
            let (benefit, cost) = self.weights[i as usize];
            result.benefit += u64::from(benefit);
            result.cost += u64::from(cost);
            result.selected.push(i);
        }
        result
    }

    fn totals(&self) -> (u64, u64) {
        self.weights.iter().fold((0, 0), |(x, y), &(b, c)| (x + u64::from(b), y + u64::from(c)))
    }

    /// The entire price schedule in linear space. Start with all vertices.
    /// Remove each block once, in order. Vertices never removed form the
    /// best zero-cost selection. The first price may be zero.
    pub fn steps(&self) -> Vec<Step> {
        // At this price even one unit of cost outweighs all benefit.
        let (total, cost) = self.totals();
        if cost == 0 {
            return Vec::new();
        }
        let free = self.solve(total + 1, 1);
        let ids: Vec<_> = (0..self.weights.len() as u32).collect();
        let mut work = vec![self.restrict(&ids, &free, false)];
        let mut steps = Vec::new();
        while let Some((part, ids)) = work.pop() {
            // The open interval is bracketed by two nested optima.
            // Common vertices are fixed, the rest outside this part are
            // excluded. At the secant price, keeping the entire difference
            // ties dropping it all. Any better cut splits the interval.
            let (benefit, cost) = part.totals();
            debug_assert!(cost > 0);
            let keep = part.solve(benefit, cost);
            if keep.iter().all(|&yes| yes) {
                steps.push(Step { benefit, cost, removed: ids });
            } else {
                // LIFO. Solve earlier exits first. Siblings share neither
                // vertices nor edges, even on a very unbalanced split.
                work.push(part.restrict(&ids, &keep, true));
                work.push(part.restrict(&ids, &keep, false));
            }
        }
        steps
    }

    /// Expand the distinct optima in order of increasing price. Prefer
    /// [Self::steps] if retaining many selections. Some nondominated sets
    /// have no supporting linear price and will never appear here.
    pub fn frontier(&self) -> impl Iterator<Item = Choice> + '_ {
        let mut kept: Vec<_> = (0..self.weights.len() as u32).collect();
        std::iter::once(Vec::new()).chain(self.steps().into_iter().map(|s| s.removed))
            .map(move |removed| {
                let mut next = removed.into_iter().peekable();
                kept.retain(|&id| next.next_if_eq(&id).is_none());
                self.choice(kept.iter().copied())
            })
    }

    fn restrict(&self, ids: &[u32], keep: &[bool], side: bool) -> (Self, Vec<u32>) {
        let mut positions = vec![u32::MAX; ids.len()];
        let mut original = Vec::new();
        let mut weights = Vec::new();
        for (i, &id) in ids.iter().enumerate() {
            if keep[i] == side {
                positions[i] = original.len() as u32;
                original.push(id);
                weights.push(self.weights[i]);
            }
        }
        let implies = self.implies.iter().filter_map(|&(a, b)| {
            let (x, y) = (positions[a as usize], positions[b as usize]);
            (x != u32::MAX && y != u32::MAX).then_some((x, y))
        }).collect();
        (Self { weights, implies }, original)
    }

    fn solve(&self, price: u64, unit: u64) -> Vec<bool> {
        let n = self.weights.len();
        if price == 0 {
            return vec![true; n];
        }
        let (source, sink) = (n, n + 1);
        let mut network = Network((0..n + 2).map(|_| Vec::new()).collect());
        // The sum of at most u32::MAX benefits fits a u64. Multiplication
        // by any u64 unit and the extra unit of capacity both fit u128.
        let mut infinite = 1;
        for (i, &(benefit, cost)) in self.weights.iter().enumerate() {
            let gain = u128::from(benefit) * u128::from(unit);
            let loss = u128::from(cost) * u128::from(price);
            if gain > loss {
                infinite += gain - loss;
                network.add(source, i, gain - loss);
            } else if gain < loss {
                network.add(i, sink, loss - gain);
            }
        }
        for &(from, to) in &self.implies {
            if from != to {
                network.add(from as usize, to as usize, infinite);
            }
        }
        network.maximum(source, sink)
    }
}

struct Arc {
    to: usize,
    reverse: usize,
    room: u128,
}

struct Network(Vec<Vec<Arc>>);

impl Network {
    fn add(&mut self, from: usize, to: usize, room: u128) {
        let (forward, reverse) = (self.0[from].len(), self.0[to].len());
        self.0[from].push(Arc { to, reverse, room });
        self.0[to].push(Arc { to: from, reverse: forward, room: 0 });
    }

    // Dinic with reverse levels and an explicit path stack. No recursion
    // through user data. The last search finds ALL nodes able to reach
    // the sink. Their complement is the largest source side of a min cut.
    fn maximum(&mut self, source: usize, sink: usize) -> Vec<bool> {
        let mut levels = vec![usize::MAX; self.0.len()];
        let mut next = vec![0; self.0.len()];
        let mut queue = Vec::new();
        let mut path: Vec<usize> = Vec::new();
        loop {
            levels.fill(usize::MAX);
            levels[sink] = 0;
            queue.clear();
            queue.push(sink);
            let mut pos = 0;
            while pos < queue.len() {
                let v = queue[pos];
                pos += 1;
                for edge in &self.0[v] {
                    let u = edge.to;
                    if levels[u] == usize::MAX && self.0[u][edge.reverse].room > 0 {
                        levels[u] = levels[v] + 1;
                        queue.push(u);
                    }
                }
            }
            if levels[source] == usize::MAX {
                return levels[..source].iter().map(|&d| d == usize::MAX).collect();
            }

            next.fill(0);
            let mut u = source;
            loop {
                if u == sink {
                    let amount = path.iter().map(|&v| self.0[v][next[v]].room).min().unwrap();
                    for v in path.drain(..) {
                        let edge = &mut self.0[v][next[v]];
                        edge.room -= amount;
                        let (to, reverse) = (edge.to, edge.reverse);
                        self.0[to][reverse].room += amount;
                    }
                    u = source;
                } else if let Some(edge) = self.0[u].get(next[u]) {
                    if edge.room > 0 && levels[edge.to] == levels[u] - 1 {
                        path.push(u);
                        u = edge.to;
                    } else {
                        next[u] += 1;
                    }
                } else if let Some(parent) = path.pop() {
                    u = parent;
                    next[u] += 1;
                } else {
                    break;
                }
            }
        }
    }
}

/// Split each observation into an input and an output. A cut through
/// the link between them pays for the observation once, even at a join.
/// A direct edit starts on the output side and cannot buy its way back.
/// Return a feasible flow on original dependencies as a lower bound.
pub(super) fn least_cost(
    children: &[Vec<u32>], changed: &[u32], protected: &[u32], prices: &[Option<u32>],
) -> Option<super::forks::MatchPlan> {
    let source = children.len() * 2;
    let sink = source + 1;
    let mut graph = Network((0..sink + 1).map(|_| Vec::new()).collect());
    let inf = 1 + prices.iter().flatten().map(|&c| u128::from(c)).sum::<u128>();
    for (i, edges) in children.iter().enumerate() {
        let capacity = prices[i].map_or(inf, u128::from);
        graph.add(2 * i, 2 * i + 1, capacity);
        for &next in edges {
            graph.add(2 * i + 1, 2 * next as usize, inf);
        }
    }
    for &i in changed { graph.add(source, 2 * i as usize + 1, inf); }
    for &i in protected { graph.add(2 * i as usize + 1, sink, inf); }
    let side = graph.maximum(source, sink);
    // A cut crossing any unpriced edge cannot be implemented.
    let mut plan = super::forks::MatchPlan { cost: 0, outputs: vec![], flow: vec![] };
    if changed.iter().any(|&i| !side[2 * i as usize + 1])
        || protected.iter().any(|&i| side[2 * i as usize + 1])
    {
        return None;
    }
    for (i, price) in prices.iter().enumerate() {
        let out = 2 * i + 1;
        if side[2 * i] && !side[out] {
            let cost = (*price)?;
            if cost != 0 { // A verified transfer needs no further experiment.
                plan.cost += u64::from(cost);
                plan.outputs.push(i as u32);
            }
        }
        for edge in &graph.0[out] {
            if edge.to >= source || edge.to == 2 * i { continue; }
            if side[out] && !side[edge.to] { return None; }
            let amount = graph.0[edge.to][edge.reverse].room;
            if amount > 0 {
                plan.flow.push((i as u32, (edge.to / 2) as u32, u64::try_from(amount).ok()?));
            }
        }
    }
    Some(plan)
}
