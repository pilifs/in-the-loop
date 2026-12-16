//! A single checked projection for detailed and summary views. All job
//! names, source locations and legacy diagnostics stay with the caller.
use itl_engine::budget::{sweep::{Index, Outcome, Proposal, Row, Terms}, Source};

pub struct Review {
    index: Index,
    violations: Vec<u32>,
}

impl Review {
    pub fn new(base: Terms, rows: Vec<Row>) -> Option<Self> {
        let (index, violations) = Index::audit(base, rows).ok()?;
        Some(Self { index, violations })
    }

    pub fn violations(&self) -> Option<Vec<u8>> {
        serde_json::to_vec(&self.violations).ok()
    }

    pub fn sweep(&self, edits: &[Proposal]) -> Option<Vec<u8>> {
        serde_json::to_vec(&self.index.sweep(edits).ok()?).ok()
    }

    /// One JSON line of counts, then fixed-width decisions and the
    /// concatenated stage flags. No temporary decision tree on either side.
    pub fn details(&self, edit: &Proposal) -> Option<Vec<u8>> {
        let mut records = Vec::new();
        let mut stages = Vec::new();
        let counts = self.index.review(edit, |d| {
            let outcome = match d.outcome {
                Outcome::Unknown => 0, Outcome::Preserved => 1,
                Outcome::Intended => 2, Outcome::Unexpected => 3,
            };
            let (limit, source) = match d.limit {
                None => (0., 0),
                Some((value, origin)) => (value, match origin {
                    Source::Explicit => 1, Source::Product => 2, Source::Floor => 3, Source::Ceiling => 4,
                }),
            };
            let signal = match d.signal { None => 0, Some(false) => 1, Some(true) => 2 };
            records.extend([outcome, u8::from(d.protected), u8::from(d.open), signal, source]);
            records.extend(limit.to_le_bytes());
            stages.extend(d.stages().map(|(_, explicit, crossed)| {
                u8::from(explicit) | (u8::from(crossed) << 1)
            }));
        }).ok()?;
        let mut bytes = serde_json::to_vec(&counts).ok()?;
        bytes.push(b'\n');
        bytes.extend(records);
        bytes.extend(stages);
        Some(bytes)
    }
}
