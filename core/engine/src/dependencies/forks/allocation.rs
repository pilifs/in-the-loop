//! A shared experiment can cover different paths in different forecasts.
//! Derive sufficient sets inside each checked forecast before combining
//! benefits. Merging the graphs would let one row use another row's evidence.
use super::{Edit, Forks, Invalid, BASE, CHANGE, EDIT, GAP};
use crate::dependencies::{limits, Error as GraphError};
use std::rc::Rc;

#[derive(Debug, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AllocationRequest {
    pub forecasts: Vec<Edit>,
    /// All primary and context inputs of each claim. Send an empty list
    /// for a claim with no primary evidence.
    pub claims: Vec<Vec<u32>>,
    /// One price per offer. For allocate, each file has one independent
    /// offer. For allocate_from, two offers may target the same file.
    pub costs: Vec<(u32, u32)>,
    pub budget: u64,
}

#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct MatchAllocation {
    /// A single set of file IDs attaining the last improvement.
    pub outputs: Vec<u32>,
    /// (price, additional forecast and claim pairs) up to the given budget.
    pub curve: Vec<(u64, u32)>,
}

/// A selection of named procedures, allowing several per file.
#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct SupplyAllocation {
    pub selected: Vec<u32>,
    pub curve: Vec<(u64, u32)>,
}

#[derive(Debug, PartialEq, Eq)]
pub enum AllocationError {
    Invalid(Invalid),
    NoForecast,
    Requirements,
    ZeroPrice,
    Limit(limits::Error),
}

impl From<Invalid> for AllocationError {
    fn from(error: Invalid) -> Self { Self::Invalid(error) }
}

type Result<T> = std::result::Result<T, AllocationError>;
// Each set contains price table positions, never occurrence IDs. An empty
// menu is impossible. Unaffected parents are omitted from conjunctions.
type Menu = Vec<Vec<u32>>;

struct Search<'a> {
    prices: &'a [u32],
    budget: u64,
    work: usize,
    space: usize,
    goals: Vec<Menu>,
}

impl Search<'_> {
    fn charge(&mut self, n: usize) -> Result<()> {
        self.work = self.work.checked_sub(n).ok_or(AllocationError::Limit(limits::Error::SearchLimit))?;
        Ok(())
    }

    fn store(&mut self, n: usize) -> Result<()> {
        self.space = self.space.checked_sub(n).ok_or(AllocationError::Limit(limits::Error::ReachLimit))?;
        Ok(())
    }

    // AND two required inputs. A superset can never improve a later union,
    // but even a costly incomparable set may be shared with a later claim.
    fn require(&mut self, prior: &mut Option<Rc<Menu>>, other: &Rc<Menu>) -> Result<()> {
        let Some(first) = prior else {
            *prior = Some(Rc::clone(other));
            return Ok(());
        };
        if first.is_empty() || Rc::ptr_eq(first, other) { return Ok(()); }
        if other.is_empty() {
            *first = Rc::clone(other);
            return Ok(());
        }
        let subset = |a: &[u32], b: &[u32]| a.len() <= b.len() && a.iter().all(|k| b.binary_search(k).is_ok());
        let mut merged = Menu::new();
        for left in first.iter() {
            'next: for right in other.iter() {
                self.charge(left.len() + right.len())?;
                let mut set = left.clone();
                set.extend_from_slice(right);
                set.sort_unstable();
                set.dedup();
                if set.iter().map(|&i| u64::from(self.prices[i as usize])).sum::<u64>() > self.budget {
                    continue;
                }
                for existing in &merged {
                    self.charge(existing.len() + set.len())?;
                    if subset(existing, &set) { continue 'next; }
                }
                merged.retain(|existing| !subset(&set, existing));
                self.store(set.len())?;
                merged.push(set);
            }
        }
        *first = Rc::new(merged);
        Ok(())
    }
}

impl Forks {
    /// Maximize additional supported pairs under a budget. Already accepted
    /// transfers stop propagation in their own forecast only. No pending or
    /// rejected offer receives speculative credit. Exhaustion is an error.
    pub fn allocate(&mut self, q: &AllocationRequest) -> Result<MatchAllocation> {
        let plan = self.optimize(q, None)?;
        let mut outputs: Vec<_> = plan.selected.iter().map(|&id| q.costs[id as usize].0).collect();
        outputs.sort_unstable();
        Ok(MatchAllocation { outputs, curve: plan.curve })
    }

    /// Separate ways to supply a file. Each price has an explicit list of
    /// required observations. It can help only in forecasts where those
    /// observations already have support, before any hypothetical matches.
    /// Selected positions refer to the caller's price table.
    pub fn allocate_from(&mut self, q: &AllocationRequest, requires: &[Vec<u32>]) -> Result<SupplyAllocation> {
        if requires.len() != q.costs.len() { return Err(AllocationError::Requirements); }
        for inputs in requires {
            let mut seen = std::collections::BTreeSet::new();
            for &id in inputs {
                if id as usize >= self.children.len() {
                    return Err(Invalid::Graph(GraphError::Unknown(id)).into());
                }
                if !seen.insert(id) { return Err(Invalid::Duplicate(id).into()); }
            }
        }
        self.optimize(q, Some(requires))
    }

    fn optimize(&mut self, q: &AllocationRequest, requires: Option<&[Vec<u32>]>) -> Result<SupplyAllocation> {
        use AllocationError::{Limit, NoForecast, ZeroPrice};
        u32::try_from(q.costs.len()).map_err(|_| Limit(limits::Error::ReachLimit))?;
        if q.forecasts.is_empty() { return Err(NoForecast); }
        let mut offers = vec![Vec::new(); self.children.len()];
        let mut prices = Vec::with_capacity(q.costs.len());
        for &(id, cost) in &q.costs {
            if cost == 0 { return Err(ZeroPrice); }
            let slot = offers.get_mut(id as usize).ok_or(Invalid::Graph(GraphError::Unknown(id)))?;
            if self.artifact(id).is_none() { return Err(Invalid::NotBytes(id).into()); }
            if requires.is_none() && !slot.is_empty() { return Err(Invalid::Duplicate(id).into()); }
            slot.push(prices.len() as u32);
            prices.push(cost);
        }
        for &id in q.claims.iter().flatten() {
            if id as usize >= self.children.len() {
                return Err(Invalid::Graph(GraphError::Unknown(id)).into());
            }
        }
        let mut search = Search { prices: &prices, budget: q.budget, work: 8_000_000, space: 2_000_000, goals: vec![] };
        for forecast in &q.forecasts {
            self.analyze(forecast)?;
            for &id in &forecast.changed {
                if !offers[id as usize].is_empty() { return Err(Invalid::Unsupported(id).into()); }
            }
            self.options(&q.claims, &offers, requires, &mut search)?;
        }
        let (answer, paid) = limits::alternatives(search.goals.into_iter(), &prices, q.budget, |_| 1)
            .map_err(Limit)?;
        let mut selected = paid;
        selected.sort_unstable();
        Ok(SupplyAllocation { selected, curve: answer.curve })
    }

    fn options(
        &self, claims: &[Vec<u32>], offers: &[Vec<u32>], requires: Option<&[Vec<u32>]>, search: &mut Search,
    ) -> Result<()> {
        let n = self.children.len();
        let affected = |id: u32| self.marks[id as usize] & CHANGE != 0;
        let eligible = |claim: &&Vec<u32>| claim.iter().any(|&k| affected(k))
            && claim.iter().all(|&k| self.marks[k as usize] & (BASE | GAP) == 0);
        let mut needed = vec![false; n];
        for &id in claims.iter().filter(eligible).flatten() {
            needed[id as usize] |= affected(id);
        }
        if !needed.contains(&true) { return Ok(()); }

        // Topological order on the affected subgraph. Matches in this
        // forecast sever paths, including paths to later direct edits.
        let mut degree = vec![0usize; n];
        for &id in self.touched.iter().filter(|&&k| affected(k)) {
            for &child in &self.children[id as usize] { degree[child as usize] += 1; }
        }
        let mut order: Vec<_> = self.touched.iter().copied()
            .filter(|&id| affected(id) && degree[id as usize] == 0).collect();
        let mut pos = 0;
        while pos < order.len() {
            let i = order[pos] as usize;
            pos += 1;
            for &child in &self.children[i] {
                let d = &mut degree[child as usize];
                *d -= 1;
                if *d == 0 && affected(child) { order.push(child); }
            }
        }
        // Avoid expanding alternatives in unrelated components and above
        // direct edits. A hidden direct edit remains a new starting point.
        let inherited = |id: u32| self.marks[id as usize] & EDIT == 0;
        for &id in order.iter().rev() {
            let i = id as usize;
            needed[i] |= self.children[i].iter().any(|&k| inherited(k) && needed[k as usize]);
        }

        let mut menus: Vec<Option<Rc<Menu>>> = vec![None; n];
        for id in order {
            let i = id as usize;
            if !needed[i] { continue; }
            let mut menu = menus[i].take().unwrap_or_default();
            // Alternative suppliers may overlap. A procedure cannot
            // bootstrap its own input with a hoped-for future match.
            let (prices, budget) = (search.prices, search.budget);
            let usable = |&k: &u32| {
                u64::from(prices[k as usize]) <= budget && requires.is_none_or(|inputs|
                    inputs[k as usize].iter().all(|&v| self.marks[v as usize] & (CHANGE | BASE | GAP) == 0))
            };
            let mut choices = offers[i].iter().copied().filter(usable).peekable();
            if choices.peek().is_some() {
                search.store(menu.iter().map(Vec::len).sum())?;
                let list = Rc::make_mut(&mut menu);
                for k in choices {
                    search.store(1)?;
                    list.push(vec![k]);
                }
            }
            for &child in &self.children[i] {
                if inherited(child) && needed[child as usize] {
                    search.require(&mut menus[child as usize], &menu)?;
                }
            }
            menus[i] = Some(menu);
        }
        for claim in claims.iter().filter(eligible) {
            let mut goal = None;
            for &id in claim {
                if let Some(menu) = &menus[id as usize] { search.require(&mut goal, menu)?; }
            }
            if let Some(menu) = goal.filter(|m| !m.is_empty()) {
                search.store(menu.iter().map(Vec::len).sum())?;
                let mut sets = Rc::unwrap_or_clone(menu);
                sets.sort_unstable();
                search.goals.push(sets);
            }
        }
        Ok(())
    }
}
