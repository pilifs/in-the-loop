//! Keep occurrence names and evidence outside the policy index. Return
//! operand provenance for the host's type-sensitive receipt encoding.
use itl_engine::budget::sweep::{Index, Proposal, Row, Terms};

pub fn inspect(base: Terms, rows: Vec<Row>, proposal: Option<Proposal>) -> Option<Vec<u8>> {
    let (index, violations) = Index::audit(base, rows).ok()?;
    let Some(edit) = proposal else {
        return serde_json::to_vec(&violations).ok();
    };
    let mut decisions = Vec::new();
    let counts = index.review(&edit, |d| {
        let stages = d.stages().map(|(_, explicit, crossed)| {
            u8::from(explicit) | (u8::from(crossed) << 1)
        }).collect::<Vec<_>>();
        decisions.push((d.outcome, d.protected, d.open, d.signal, d.limit, stages));
    }).ok()?;
    serde_json::to_vec(&(violations, counts, decisions)).ok().filter(|bytes| bytes.len() <= 32 << 20)
}
