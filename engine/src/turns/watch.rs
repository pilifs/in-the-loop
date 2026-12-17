//! Continue an authenticated turn comparison. Stable context commitments
//! let a later observation connect formerly independent replay slots.
use super::{Digest, Summary};
use crate::causal::Alternatives;
use crate::continuity::{Error, Invalid, Log, Occurrence, Starts};

/// The importer verifies the original signature and response, and binds
/// each proposal to a full request at its original occurrence.
pub struct Observation {
    pub claim: Occurrence<Digest>,
    pub launch: Option<Digest>,
    pub before: Digest,
}

/// A single writer for the continuity log and every alternative. The
/// original is lane zero. No further edits are admitted after registration.
pub struct Watch {
    log: Log,
    choices: Alternatives<Digest>,
    width: usize,
}

impl Watch {
    /// Establish the original and the alternatives on the same nonempty
    /// prefix. Offsets within a proposal must be strictly increasing.
    pub fn new(rows: &[Observation], proposals: &[Vec<(u64, Digest)>]) -> Option<Self> {
        if rows.is_empty() || proposals.is_empty() { return None; }
        let width = proposals.len().checked_add(1)?;
        let mut watch = Self {
            log: Log::new(Starts::RetryUnbound),
            choices: Alternatives::new(width)?,
            width,
        };
        let mut edits = vec![None; rows.len()];
        for (lane, proposal) in proposals.iter().enumerate() {
            let mut previous = None;
            for &(at, request) in proposal {
                if previous.is_some_and(|p| at <= p) { return None; }
                previous = Some(at);
                let i = usize::try_from(at).ok()?;
                // Validate eligibility even for a no-op.
                let group = edits.get_mut(i)?.get_or_insert_with(Vec::new);
                if rows[i].before != request {
                    group.push(lane + 1);
                }
            }
        }
        let gaps = watch.check(0, rows).ok()?;
        for ((row, gap), edit) in rows.iter().zip(gaps).zip(edits) {
            if edit.is_some() && (gap || watch.choices.blocked(0, &row.claim.stream)?
                || row.launch.is_some_and(|key| watch.choices.blocked(0, &key) == Some(true)))
            {
                return None;
            }
            watch.accept(row, gap, edit.as_deref().unwrap_or_default());
        }
        Some(watch)
    }

    fn check(&mut self, first: usize, rows: &[Observation]) -> Result<Vec<bool>, Error> {
        if rows.is_empty() {
            return Err(Error { offset: self.log.index().count() as usize, reason: Invalid::Offset });
        }
        let claims: Vec<_> = rows.iter().map(|r| (r.claim, u64::from(!r.claim.complete))).collect();
        self.log.append(first, &claims)
    }

    fn accept(&mut self, row: &Observation, gap: bool, edits: &[usize]) {
        let keys = [row.claim.stream, row.launch.unwrap_or_default()];
        let writes = &keys[..1 + usize::from(row.launch.is_some())];
        // The log already checked offset arithmetic and the only edit
        // indices are allocated locally, strictly below width.
        self.choices.push(self.choices.next_offset(), &[], writes, !gap && row.claim.complete, edits)
            .expect("validated turn position and alternatives");
    }

    /// Reject a conflicting suffix before advancing any alternative.
    /// The returned gaps and the disclosure index refer to original turns.
    pub fn append(&mut self, first: usize, rows: &[Observation]) -> Result<Vec<bool>, Error> {
        let gaps = self.check(first, rows)?;
        for (row, &gap) in rows.iter().zip(&gaps) {
            self.accept(row, gap, &[]);
        }
        Ok(gaps)
    }

    pub fn log(&self) -> &Log { &self.log }

    /// Original followed by proposals in registration order. No submission
    /// links are inferred on a growing selection.
    pub fn summaries(&self) -> Vec<Summary> {
        (0..self.width).map(|i| {
            let row = self.choices.summary(i).expect("registered choice");
            Summary {
                recorded: row.same as usize, fresh: row.changed as usize,
                dependent: row.dependent as usize, unknown: row.unknown as usize,
                first: row.first, ..Summary::default()
            }
        }).collect()
    }
}
