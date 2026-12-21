//! Continue an authenticated turn comparison. Stable context commitments
//! let a later observation connect formerly independent replay slots.
use super::{Digest, Summary};
use crate::causal::Attributed;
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
    review: Attributed<Digest, u32, Digest>,
}

impl Watch {
    /// Establish the original and the alternatives on the same nonempty
    /// prefix. Offsets within a proposal must be strictly increasing.
    pub fn new(rows: &[Observation], proposals: &[Vec<(u64, Digest)>]) -> Option<Self> {
        Self::with_references(rows, proposals, &[], Vec::new())
    }

    /// Each eligible source has a stable coordinate assigned by the
    /// importer. Its comparison context is the observed thread from that
    /// exact occurrence. An omitted coordinate cannot claim references.
    pub fn with_references(
        rows: &[Observation], proposals: &[Vec<(u64, Digest)>], coordinates: &[Option<u32>],
        references: Vec<(Option<(u32, Option<Digest>)>, bool)>,
    ) -> Option<Self> {
        if rows.is_empty() || proposals.is_empty() { return None; }
        let width = proposals.len().checked_add(1)?;
        let mut watch = Self {
            log: Log::new(Starts::RetryUnbound),
            review: Attributed::new(width, references)?,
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
        let gaps = watch.check(0, rows, coordinates).ok()?;
        for (i, ((row, gap), edit)) in rows.iter().zip(gaps).zip(edits).enumerate() {
            if edit.is_some() && (gap || watch.review.choices().blocked(0, &row.claim.stream)?
                || row.launch.is_some_and(|key| watch.review.choices().blocked(0, &key) == Some(true)))
            {
                return None;
            }
            watch.accept(row, gap, edit.as_deref().unwrap_or_default(), coordinates.get(i).copied().flatten());
        }
        Some(watch)
    }

    fn check(
        &mut self, first: usize, rows: &[Observation], coordinates: &[Option<u32>],
    ) -> Result<Vec<bool>, Error> {
        let expected = if self.review.origins().is_empty() { 0 } else { rows.len() };
        if rows.is_empty() || coordinates.len() != expected {
            return Err(Error { offset: self.log.index().count() as usize, reason: Invalid::Offset });
        }
        let claims: Vec<_> = rows.iter().map(|r| (r.claim, u64::from(!r.claim.complete))).collect();
        self.log.append(first, &claims)
    }

    fn accept(&mut self, row: &Observation, gap: bool, edits: &[usize], source: Option<u32>) {
        let keys = [row.claim.stream, row.launch.unwrap_or_default()];
        let writes = &keys[..1 + usize::from(row.launch.is_some())];
        // The log already checked offset arithmetic and the only edit
        // indices are allocated locally, strictly below width.
        let offset = self.review.choices().next_offset();
        let link = source.map(|key| (key, row.claim.observed));
        self.review.push(offset, &[], writes, !gap && row.claim.complete, edits, link)
            .expect("validated turn position and alternatives");
    }

    /// Reject a conflicting suffix before advancing any alternative.
    /// The returned gaps and the disclosure index refer to original turns.
    pub fn append(&mut self, first: usize, rows: &[Observation]) -> Result<Vec<bool>, Error> {
        self.append_with_sources(first, rows, &[])
    }

    /// Supply one coordinate option per occurrence for a nonempty
    /// reference inventory. A missing projection rejects the whole suffix.
    pub fn append_with_sources(
        &mut self, first: usize, rows: &[Observation], coordinates: &[Option<u32>],
    ) -> Result<Vec<bool>, Error> {
        self.append_with_ambiguities(first, rows, coordinates, &[])
    }

    /// Coordinates at which an unlocated source could also have appeared.
    /// Validate the *whole* batch before retracting any previous origin.
    pub fn append_with_ambiguities(
        &mut self, first: usize, rows: &[Observation], coordinates: &[Option<u32>], uncertain: &[u32],
    ) -> Result<Vec<bool>, Error> {
        let gaps = self.check(first, rows, coordinates)?;
        self.mark_ambiguous(uncertain);
        for (i, (row, &gap)) in rows.iter().zip(&gaps).enumerate() {
            self.accept(row, gap, &[], coordinates.get(i).copied().flatten());
        }
        Ok(gaps)
    }

    pub fn mark_ambiguous(&mut self, keys: &[u32]) {
        for key in keys { self.review.mark_ambiguous(key); }
    }

    pub fn log(&self) -> &Log { &self.log }

    pub fn review(&self) -> &Attributed<Digest, u32, Digest> { &self.review }

    /// Original followed by proposals in registration order. Counts only
    /// include references supported at the current cut.
    pub fn summaries(&self) -> Vec<Summary> {
        let choices = self.review.choices();
        (0..choices.width()).map(|i| {
            let row = choices.summary(i).expect("registered choice");
            let (lost, tagged) = self.review.lost(i).expect("registered choice");
            Summary {
                recorded: row.same as usize, fresh: row.changed as usize,
                dependent: row.dependent as usize, unknown: row.unknown as usize,
                first: row.first, lost: lost as usize, tagged: tagged as usize
            }
        }).collect()
    }
}
