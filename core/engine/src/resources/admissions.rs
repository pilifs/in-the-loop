//! Compile occupancy and reservation evidence together. Source identity,
//! units and display labels belong to the caller. Intervals give lower
//! bounds only. An exact snapshot includes even charges whose owners have
//! no receipt. No release or later queue decision is inferred.
use super::occupancy::{self, Active, Record};
use super::{Index, Observation, Resources, Tie, ALL, SLOTS};
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Charge(pub f64, pub u64);

#[derive(Debug, Deserialize)]
pub struct Snapshot {
    pub floor: u64,
    /// The reservation followed by an optional probe with headroom.
    /// Available size may be unknown on either probe.
    pub probes: Vec<(Charge, Option<u64>)>,
}

#[derive(Debug, Deserialize)]
pub struct Budget {
    pub limit: Charge,
    pub requested: Charge,
    pub snapshot: Option<Snapshot>,
}

#[derive(Debug, Deserialize)]
pub struct Request {
    pub slots: u64,
    /// Omit for an entire slots-only comparison.
    pub budget: Option<Budget>,
    /// The admission must leave one slot available for another request.
    pub reserve: bool,
    /// Whether this source can support a decision under the caller's policy.
    pub eligible: bool,
    pub labels: [bool; 2],
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub enum Error {
    Shape,
    Occupancy(occupancy::Error),
    Charge(usize),
    Floor(usize),
    /// The supplied rates require the originating summation semantics.
    Precision,
    Index(super::Error),
}

type Amount = (u64, f64, u64);

/// All positions here refer to the input. Only the compiled gate uses
/// display order. A withheld observation can still show its lower bound.
#[derive(Debug, Serialize)]
pub struct Baseline {
    pub order: Vec<u32>,
    pub peers: Vec<Option<Vec<u32>>>,
    pub demand: Vec<Option<(Amount, bool)>>,
    /// Members, total demand and whole rate already occupied by peers.
    pub ties: Vec<(Vec<u32>, Amount, u64)>,
}

fn amount(r: Resources) -> Amount { (r.slots, r.rate, r.size) }

fn combine(slots: u64, Charge(rate, size): Charge) -> Resources { Resources { slots, rate, size } }

impl Charge {
    fn valid(self) -> bool {
        self.0.is_finite() && self.0 > 0.0 && self.1 > 0
    }

    fn covers(self, other: Self) -> bool {
        self.0 == other.0 && self.1 >= other.1
    }

    fn append(&mut self, Charge(rate, size): Self) -> Result<(), Error> {
        if rate > (1u64 << 53) as f64 - self.0 { return Err(Error::Precision); }
        self.0 += rate;
        self.1 = self.1.checked_add(size).ok_or(Error::Precision)?;
        Ok(())
    }

    // Summation of active rates differs between runtime versions. Only
    // accept an exact accumulation. Add the final request separately.
    fn accumulate(&mut self, next: Self) -> Result<(), Error> {
        let (a, b) = (self.0.max(next.0), self.0.min(next.0));
        self.append(next)?;
        if self.0 - a != b { return Err(Error::Precision); }
        Ok(())
    }
}

struct Inputs<'a> {
    records: &'a [Record],
    requests: &'a [Option<Request>],
    charges: &'a [Charge],
    slots_only: bool,
}

impl Inputs<'_> {
    fn request(&self, position: u32) -> Result<&Request, Error> {
        self.requests[position as usize].as_ref().ok_or(Error::Shape)
    }

    fn lower(&self, peers: &[u32]) -> Result<Charge, Error> {
        let mut cost = Charge(0.0, 0);
        for &peer in peers {
            let budget = self.request(peer)?.budget.as_ref().ok_or(Error::Shape)?;
            let Charge(rate, size) = budget.requested;
            cost.append(Charge(rate.floor(), size))?;
        }
        Ok(cost)
    }

    fn measure(&self, i: usize, peers: &[u32], budget: &Budget, check: &Snapshot)
        -> Result<Charge, Error>
    {
        let Record::Claim(_, claim) = &self.records[i] else { return Err(Error::Charge(i)) };
        let charge = |active: Active| {
            active.1.and_then(|k| self.charges.get(k as usize).copied())
                .filter(|c| c.valid()).ok_or(Error::Charge(i))
        };
        let own = charge(claim.own)?;
        if !own.covers(budget.requested) || check.probes.len() != 1 + usize::from(self.request(i as u32)?.reserve) {
            return Err(Error::Charge(i));
        }
        let mut tested = own;
        for (k, &(probe, available)) in check.probes.iter().enumerate() {
            if !probe.valid() || probe.0 < own.0 || probe.1 < own.1
                || k == 0 && (probe.0 != own.0 || probe.1 != own.1)
            {
                return Err(Error::Charge(i));
            }
            if available.is_some_and(|size| size.saturating_sub(check.floor) < probe.1) {
                return Err(Error::Floor(i));
            }
            tested = probe;
        }
        let mut total = Charge(0.0, 0);
        let mut known = peers.iter().peekable();
        for &entry in &claim.active {
            let actual = charge(entry)?;
            total.accumulate(actual)?;
            if let Some(&&peer) = known.peek() {
                let Record::Claim(_, previous) = &self.records[peer as usize] else { return Err(Error::Shape) };
                if previous.own.0 == entry.0 {
                    let other = self.request(peer)?.budget.as_ref().ok_or(Error::Shape)?;
                    if !actual.covers(other.requested) { return Err(Error::Charge(i)); }
                    known.next();
                }
            }
        }
        if known.next().is_some() { return Err(Error::Shape); }
        total.append(tested)?;
        Ok(total)
    }

    fn observation(&self, i: usize, peers: Option<&[u32]>) -> Result<Option<(Observation, bool)>, Error> {
        let claim = match &self.records[i] {
            Record::Claim(_, c) => Some(c),
            Record::Interval(_, _) => None,
        };
        let Some(r) = &self.requests[i] else {
            return if matches!(self.records[i], Record::Interval(None, _)) { Ok(None) }
                   else { Err(Error::Shape) };
        };
        if r.budget.is_none() != self.slots_only || r.reserve && claim.is_none() || r.slots == 0 {
            return Err(Error::Shape);
        }
        let measured = r.budget.as_ref().and_then(|b| b.snapshot.as_ref());
        if measured.is_none() && claim.is_some_and(|c| c.own.1.is_some() || c.active.iter().any(|a| a.1.is_some())) {
            return Err(Error::Charge(i));
        }
        if self.slots_only && peers.is_none() { return Ok(None); }
        let peers = peers.unwrap_or_default();
        let occupied = claim.map_or(peers.len(), |c| c.active.len());
        let slots = occupied as u64 + 1 + u64::from(r.reserve);
        let mut exact = if claim.is_some() { SLOTS } else { 0 };
        let mut eligible = r.eligible;
        let (limit, need, single) = if let Some(b) = &r.budget {
            if !b.requested.valid() || !b.limit.valid() { return Err(Error::Charge(i)); }
            let cost = if let Some(check) = measured {
                exact = ALL;
                self.measure(i, peers, b, check)?
            } else {
                for &peer in peers { eligible &= self.request(peer)?.eligible; }
                let mut cost = self.lower(peers)?;
                cost.append(b.requested)?;
                cost
            };
            (b.limit, cost, b.requested.0)
        } else {
            // Neutral dimensions have equal limits and demand at every slot.
            (Charge(1.0, 1), Charge(1.0, 1), 0.0)
        };
        Ok(Some((Observation {
            limit: combine(r.slots, limit), need: combine(slots, need), single, exact, labels: r.labels,
        }, eligible)))
    }
}

/// Compile once. A failed baseline yields no usable comparison. Charge IDs
/// refer to an interned table, shared across the whole capture. An absent
/// request keeps the observation's position in every alternative.
pub fn compile(
    records: &[Record], requests: &[Option<Request>], charges: &[Charge], slots_only: bool,
    tolerance: f64, links: usize,
) -> Result<(Index, Baseline), Error> {
    if records.len() != requests.len() { return Err(Error::Shape); }
    let input = Inputs { records, requests, charges, slots_only };
    let occupancy::Projection { order, peers, ties } = occupancy::project(records, links).map_err(Error::Occupancy)?;
    let mut rank = vec![0; order.len()];
    let mut demand = vec![None; order.len()];
    let mut rows = Vec::with_capacity(order.len());
    for &position in &order {
        let i = position as usize;
        rank[i] = rows.len() as u32;
        let row = input.observation(i, peers[i].as_deref())?;
        if let Some((r, eligible)) = row {
            if !r.valid(tolerance) { return Err(Error::Index(super::Error::Baseline(i))); }
            demand[i] = Some((amount(r.need), eligible));
        }
        rows.push(row.and_then(|(r, eligible)| eligible.then_some(r)));
    }
    let mut groups = Vec::new();
    let mut bounds = Vec::new();
    for members in ties {
        let first = members[0] as usize;
        let prior = peers[first].as_ref().ok_or(Error::Shape)?;
        let base = if slots_only { Charge(1.0, 1) } else { input.lower(prior)? };
        let slots = (prior.len() + members.len()) as u64;
        let mut total = base;
        let original = input.request(members[0])?;
        if let Some(b) = &original.budget {
            total.append(input.lower(&members)?)?;
            let limit = combine(original.slots, b.limit);
            let need = combine(slots, total);
            if need.exceeded(limit, 0.0, tolerance) != 0 { return Err(Error::Charge(first)); }
        }
        if members.iter().any(|&i| rows[rank[i as usize] as usize].is_none()) { continue; }
        groups.push(Tie {
            base: combine(prior.len() as u64, base),
            members: members.iter().map(|&i| rank[i as usize]).collect(),
        });
        bounds.push((members, amount(combine(slots, total)), base.0 as u64));
    }
    let index = Index::new(tolerance, rows, groups).map_err(Error::Index)?;
    Ok((index, Baseline { order, peers, demand, ties: bounds }))
}
