//! Compare policy start positions or losses of corroborating evidence.
//! Each lane uses the same ordered decision rule and counters.
use super::{variations, Step};
use crate::dependencies::leaves_first;
use serde::{Deserialize, Serialize};

#[derive(Default, Serialize)]
pub struct Summary {
    /// Previously supported decisions that lose their own baseline.
    pub missing: usize,
    pub direct: usize,
    pub unexpected: usize,
    pub dependent: usize,
    pub unknown: usize,
    pub lost: usize,
    pub passes: usize,
    pub first: Option<usize>,
    pub first_lost: Option<usize>,
}

/// Count 64 populations side by side. At most u32::MAX observations.
#[derive(Default)]
struct Counts([u64; 32]);

impl Counts {
    fn add(&mut self, mut mask: u64) {
        for word in &mut self.0 {
            if mask == 0 { break; }
            let carry = mask & *word;
            *word ^= mask;
            mask = carry;
        }
    }

    fn get(&self, bit: usize) -> usize {
        self.0.iter().rev().fold(0, |n, word| (n << 1) | ((word >> bit) & 1) as usize)
    }
}

fn first(
    mut mask: u64, seen: &mut u64, out: &mut [Summary], mut set: impl FnMut(&mut Summary),
) {
    mask &= !*seen;
    *seen |= mask;
    while mask != 0 {
        set(&mut out[mask.trailing_zeros() as usize]);
        mask &= mask - 1;
    }
}

fn summarize(
    steps: &[Step], labels: &[[bool; 3]], width: usize, masks: impl FnMut(usize) -> (u64, u64),
) -> Option<Vec<Summary>> {
    let mut counts: [Counts; 7] = Default::default();
    let (mut changed, mut lost) = (0, 0);
    let mut out: Vec<_> = (0..width).map(|_| Summary::default()).collect();
    variations(steps, width as u32, masks, |i, direct, dependent, unknown, missing| {
        let [allowed, protect, passed] = labels[i];
        let blocked = direct | dependent;
        counts[0].add(direct);
        if !allowed { counts[1].add(direct); }
        counts[2].add(dependent);
        counts[3].add(unknown);
        first(direct, &mut changed, &mut out, |s| s.first = Some(i));
        if protect {
            counts[4].add(blocked | unknown);
            first(blocked | unknown, &mut lost, &mut out, |s| s.first_lost = Some(i));
        }
        if passed { counts[5].add(blocked); }
        counts[6].add(missing);
    }).ok()?;
    for (bit, row) in out.iter_mut().enumerate() {
        row.direct = counts[0].get(bit);
        row.unexpected = counts[1].get(bit);
        row.dependent = counts[2].get(bit);
        row.unknown = counts[3].get(bit);
        row.lost = counts[4].get(bit);
        row.passes = counts[5].get(bit);
        row.missing = counts[6].get(bit);
    }
    Some(out)
}

/// Input positions increase in recorded clock order. A cut names the
/// first position at its instant. Undated rows follow the dated prefix.
pub fn cutovers(
    steps: &[Step], labels: &[[bool; 3]], dated: usize, cuts: &[usize],
) -> Option<Vec<Summary>> {
    if dated > steps.len() || labels.len() != steps.len() || cuts.len() > 4096
        || cuts.iter().any(|&i| i >= dated) || cuts.windows(2).any(|p| p[0] >= p[1])
    {
        return None;
    }
    let mut results = Vec::with_capacity(cuts.len());
    for group in cuts.chunks(64) {
        let mut active = 0u64;
        let mut starts = group.iter().enumerate().peekable();
        results.extend(summarize(steps, labels, group.len(), |i| {
            if starts.peek().is_some_and(|(_, &pos)| pos == i) {
                active |= 1 << starts.next().unwrap().0;
            }
            (if i < dated { active } else { 0 }, 0)
        })?);
    }
    Some(results)
}

/// Observation supporting this decision and the roots of all required
/// substitution lines. These IDs are in the observation table. Step
/// source positions refer to earlier decisions.
#[derive(Clone, Debug, Deserialize)]
pub struct Basis(pub u32, pub Vec<u32>);

/// Replay independent sets of evidence losses under a fixed policy.
/// Losing any alternative, even a non-witness, can conceal another pass.
/// A successful baseline thus needs the entire line as well as its own
/// observation. An unsupported baseline never gains support by deletion.
///
/// Build the forest once. In each group of 64 scenarios, first propagate
/// losses from leaves to roots. Then evaluate decisions in causal order.
/// No transitive coverage matrix or per-scenario copy of the state.
pub fn losses(
    steps: &[Step], labels: &[[bool; 3]], parents: &[Option<u32>],
    bases: &[Basis], scenarios: &[Vec<u32>],
) -> Option<Vec<Summary>> {
    if steps.len() != labels.len() || steps.len() != bases.len() || scenarios.len() > 4096 {
        return None;
    }
    let order = leaves_first(parents.len(), |i| parents[i]).ok()?;
    for Basis(id, roots) in bases {
        if *id as usize >= parents.len() || roots.iter().any(|&r| r as usize >= parents.len()) {
            return None;
        }
    }
    let mut own = vec![0u64; parents.len()];
    let mut line = vec![0u64; parents.len()];
    let mut results = Vec::with_capacity(scenarios.len());
    for group in scenarios.chunks(64) {
        line.fill(0);
        own.fill(0);
        for (bit, lost) in group.iter().enumerate() {
            for &id in lost {
                *own.get_mut(id as usize)? |= 1 << bit;
            }
        }
        for &id in &order {
            let i = id as usize;
            line[i] |= own[i];
            if let Some(parent) = parents[i] {
                line[parent as usize] |= line[i];
            }
        }
        results.extend(summarize(steps, labels, group.len(), |i| {
            let Basis(id, roots) = &bases[i];
            let missing = roots.iter().fold(own[*id as usize], |mask, &r| mask | line[r as usize]);
            (u64::MAX, missing)
        })?);
    }
    Some(results)
}
