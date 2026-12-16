//! Apply one proposed gate at each selected position, including all ties
//! at that boundary. A source without a position remains unassessed.
use super::{sweep, Step};
use serde::Serialize;

#[derive(Default, Serialize)]
pub struct Summary {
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
        let mut counts: [Counts; 6] = Default::default();
        let (mut changed, mut lost) = (0, 0);
        let mut out: Vec<_> = group.iter().map(|_| Summary::default()).collect();
        let mut active = 0u64;
        let mut starts = group.iter().enumerate().peekable();
        sweep(steps, group.len() as u32, |i| {
            if starts.peek().is_some_and(|(_, &pos)| pos == i) {
                active |= 1 << starts.next().unwrap().0;
            }
            if i < dated { active } else { 0 }
        }, |i, direct, dependent, unknown| {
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
        }).ok()?;
        for (bit, row) in out.iter_mut().enumerate() {
            row.direct = counts[0].get(bit);
            row.unexpected = counts[1].get(bit);
            row.dependent = counts[2].get(bit);
            row.unknown = counts[3].get(bit);
            row.lost = counts[4].get(bit);
            row.passes = counts[5].get(bit);
        }
        results.extend(out);
    }
    Some(results)
}
