//! Review each supported request as an independent change. No candidate
//! digest, request or response from this experiment leaves the engine.
use super::{Forks, Outcome, Turn};

/// Row i lists the baseline replies lost by changing just input i, including
/// its own. Empty rows have no supported baseline reply. Offsets start at
/// zero. Bound the worst case where every reply depends on every earlier one.
pub fn survey(turns: &[Turn]) -> Option<Vec<Vec<u32>>> {
    if turns.len() > 2048 { return None; }
    Forks::new(turns.to_vec())?.survey()
}

impl Forks {
    /// Compute single-turn losses on this same verified baseline.
    pub fn survey(&self) -> Option<Vec<Vec<u32>>> {
        if self.baseline.len() > 2048 { return None; }
        let baseline = self.baseline();
        let supported: Vec<_> = baseline.iter().enumerate()
            .filter(|(_, d)| matches!(d, Outcome::Recorded(_)))
            .map(|(i, _)| vec![i as u32]).collect();
        let mut lost = vec![Vec::new(); baseline.len()];
        self.graph.sweep(&supported, &supported, |from, to| {
            lost[supported[from as usize][0] as usize].push(supported[to as usize][0]);
            Ok(())
        }).ok()?;

        // Audit the reachability shortcut against the actual transition,
        // retaining original partition offsets. Flip one bit solely to force
        // inequality at this occurrence. Never issue the synthetic request.
        for (n, choice) in supported.iter().enumerate() {
            if n % 32 != 0 && n + 1 != supported.len() { continue; }
            let target = choice[0] as usize;
            let mut edit = self.index.event(target as u64)?.input;
            edit.requested[0] ^= 1;
            let mut checked = Vec::new();
            let mut valid = true;
            self.index.edit(target as u64, &edit, |at, d, effects| {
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

    /// Count linked observations and a tagged subset that lose their
    /// original support for each independent edit. Collapse repeated links
    /// before traversing the same graph as the reply survey. No output
    /// matrix, even if every change reaches every observation.
    pub fn exposure(&self, links: &[(usize, bool)]) -> Option<Vec<(usize, usize)>> {
        if links.iter().any(|&(i, _)| i >= self.baseline.len()) {
            return None;
        }
        // A supported reply can only have supported ancestors. Earlier
        // interruptions therefore earn no new loss in this projection.
        let supported = links.iter().filter_map(|&(i, tag)| {
            matches!(self.baseline[i], Outcome::Recorded(_)).then_some((i as u32, tag))
        });
        self.graph.reach_counts(supported).ok()
    }
}
