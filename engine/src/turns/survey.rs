//! Review each supported request as an independent change. No candidate
//! digest, request or response from this experiment leaves the engine.
use super::{Outcome, Review, Turn};
use crate::{dependencies::Graph, Event, Owner};
use std::collections::HashMap;

/// Row i lists the baseline replies lost by changing just input i, including
/// its own. Empty rows have no supported baseline reply. Offsets start at
/// zero. Bound the worst case where every reply depends on every earlier one.
pub fn survey(turns: &[Turn]) -> Option<Vec<Vec<u32>>> {
    if turns.len() > 2048 || turns.iter().any(|t| t.before != t.requested) {
        return None;
    }
    // A turn reads and updates both contexts. Only the latest occurrence
    // per key is a direct predecessor. Preserve all joins and interruptions.
    let mut last = HashMap::new();
    let mut parents = Vec::with_capacity(turns.len());
    for (i, turn) in turns.iter().enumerate() {
        let mut row = Vec::new();
        for key in std::iter::once(turn.session).chain(turn.launch) {
            if let Some(p) = last.insert(key, i as u32) {
                if p != i as u32 && row.first() != Some(&p) {
                    row.push(p);
                }
            }
        }
        parents.push(row);
    }
    let graph = Graph::new(&parents).ok()?;
    // Reproduce the scalar baseline independently of the grouping.
    let mut tape: Vec<_> = turns.iter().map(|&input| Event { run: 0, input }).collect();
    let mut baseline = Vec::with_capacity(tape.len());
    Owner::new(Review, 1).replay(0, &tape, |_, d, _| baseline.push(d)).ok()?;
    let supported: Vec<_> = baseline.iter().enumerate()
        .filter(|(_, d)| matches!(d, Outcome::Recorded(_)))
        .map(|(i, _)| vec![i as u32]).collect();
    let mut lost = vec![Vec::new(); tape.len()];
    graph.sweep(&supported, &supported, |from, to| {
        lost[supported[from as usize][0] as usize].push(supported[to as usize][0]);
        Ok(())
    }).ok()?;

    // Audit the reachability shortcut against the actual transition,
    // retaining original partition offsets. Flip one bit solely to force
    // inequality at this occurrence. Never issue the synthetic request.
    let slots = graph.components();
    let runs = slots.iter().max().map_or(0, |id| *id as usize + 1);
    for (event, run) in tape.iter_mut().zip(slots) {
        event.run = run;
    }
    let prefix = Owner::new(Review, runs);
    let index = prefix.index(0, &tape).ok()?;
    for (n, choice) in supported.iter().enumerate() {
        if n % 32 != 0 && n + 1 != supported.len() { continue; }
        let target = choice[0] as usize;
        let mut edit = turns[target];
        edit.requested[0] ^= 1;
        let mut checked = Vec::new();
        let mut valid = true;
        index.edit(target as u64, &edit, |at, d, effects| {
            let i = at.offset as usize;
            if i == target {
                valid &= d == Outcome::Fresh && effects == [edit.requested];
            } else {
                valid &= effects.is_empty();
            }
            if matches!(baseline[i], Outcome::Recorded(_)) && d != baseline[i] {
                valid &= i == target || d == Outcome::Dependent(target as u64);
                checked.push(i as u32);
            }
        })?;
        if !valid || checked != lost[target] { return None; }
    }
    Some(lost)
}
