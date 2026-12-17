//! Compare coordinated proposals on the same observations. Eligibility
//! depends on request equality, never on a candidate's hypothetical reply.
use super::{Digest, Forks, Outcome};
use serde::Serialize;

/// Counts after a proposal. The first fresh request is a zero-based
/// offset. Lost references count only links to previously recorded replies.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize)]
pub struct Summary {
    pub first: Option<u64>,
    pub recorded: usize,
    pub fresh: usize,
    pub dependent: usize,
    pub unknown: usize,
    pub lost: usize,
    pub tagged: usize,
}

impl Forks {
    /// Each proposal is a strictly ordered sequence of request replacements.
    /// An empty proposal requests the baseline. Each observation links to
    /// one original turn, with an optional tag to count a subset. Audit both
    /// ends and every 64th alternative by replaying the unpartitioned rule.
    pub fn sweep(
        &self, proposals: &[Vec<(u64, Digest)>], links: &[(usize, bool)],
    ) -> Option<Vec<Summary>> {
        let mut changes = Vec::with_capacity(proposals.len());
        for edits in proposals {
            if edits.windows(2).any(|p| p[0].0 >= p[1].0) { return None; }
            let mut roots = Vec::with_capacity(edits.len());
            for &(i, requested) in edits {
                if self.replacement(i, requested)?.before != requested {
                    roots.push(i as u32);
                }
            }
            changes.push(roots);
        }

        // A recorded or unknown turn has no blocked ancestor. Reaching
        // it makes it fresh if it is an active root, dependent otherwise.
        // An existing dependency can change its cause but stays dependent.
        let mut observations = Vec::with_capacity(self.baseline.len());
        let (mut recorded, mut unknown) = (0, 0);
        for (i, row) in self.baseline.iter().enumerate() {
            let available = match row {
                Outcome::Recorded(_) => { recorded += 1; true }
                Outcome::Unknown => { unknown += 1; false }
                Outcome::Dependent(_) => continue,
                Outcome::Fresh => return None,
            };
            observations.push((i as u32, [available, !available, false, false]));
        }
        for &(i, tag) in links {
            if matches!(self.baseline.get(i)?, Outcome::Recorded(_)) {
                observations.push((i as u32, [false, false, true, tag]));
            }
        }
        let totals = self.graph.frontiers(&changes, &observations).ok()?;
        let mut results = Vec::with_capacity(totals.len());
        for (i, total) in totals.into_iter().enumerate() {
            let [lost_replies, resolved, lost, tagged] = total.reached;
            let recorded = recorded - lost_replies;
            let unknown = unknown - resolved;
            let fresh = total.active;
            let row = Summary {
                first: changes[i].first().copied().map(u64::from),
                recorded, fresh, unknown, lost, tagged,
                dependent: self.baseline.len() - recorded - unknown - fresh,
            };
            if (i == 0 || (i + 1) % 64 == 0 || i + 1 == proposals.len())
                && row != self.reference(&proposals[i], links)?
            {
                return None;
            }
            results.push(row);
        }
        Some(results)
    }

    fn reference(&self, edits: &[(u64, Digest)], links: &[(usize, bool)]) -> Option<Summary> {
        let mut retained = Vec::with_capacity(self.baseline.len());
        let mut counts = Summary::default();
        self.scan(edits, |i, outcome| {
            retained.push(matches!(outcome, Outcome::Recorded(_)));
            match outcome {
                Outcome::Recorded(_) => counts.recorded += 1,
                Outcome::Unknown => counts.unknown += 1,
                Outcome::Dependent(_) => counts.dependent += 1,
                Outcome::Fresh => {
                    counts.first.get_or_insert(i);
                    counts.fresh += 1;
                }
            }
            Some(())
        })?;
        for &(i, tag) in links {
            if matches!(self.baseline[i], Outcome::Recorded(_)) && !retained[i] {
                counts.lost += 1;
                counts.tagged += usize::from(tag);
            }
        }
        Some(counts)
    }
}
