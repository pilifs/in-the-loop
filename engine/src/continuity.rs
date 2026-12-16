//! Check a selection of independently attested occurrences before using
//! results. Signature and envelope verification belong to the importer.
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};

/// The adapter interns commitments in their respective identity domains.
/// Positions are one-based within each stream. Each occurrence uses a
/// one-time issuer. An incomplete close cannot establish a continuation.
#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Occurrence {
    pub receipt: u32,
    pub issuer: u32,
    pub stream: u32,
    pub position: u64,
    pub parent: Option<u32>,
    pub resume: Option<u32>,
    pub observed: Option<u32>,
    pub complete: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Invalid {
    Position,
    Issuer,
    Owner,
    Parent,
    Resume,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub struct Error {
    pub offset: usize,
    pub reason: Invalid,
}

/// A true bit means earlier context is missing. Such a gap is compatible
/// with an absent parent, never with a contradictory one. No partial
/// projection is returned when any occurrence breaks the chain.
pub fn gaps(rows: &[Occurrence]) -> Result<Vec<bool>, Error> {
    let mut previous = HashMap::<u32, &Occurrence>::new();
    let mut owners = HashMap::new();
    let mut issuers = HashSet::with_capacity(rows.len());
    let mut commitments = HashSet::with_capacity(rows.len());
    let mut gaps = Vec::with_capacity(rows.len());
    for (offset, row) in rows.iter().enumerate() {
        let reject = |reason| Error { offset, reason };
        if row.position == 0 || (row.position > 1 && row.resume.is_none()) {
            return Err(reject(Invalid::Position));
        }
        if !issuers.insert(row.issuer) {
            return Err(reject(Invalid::Issuer));
        }
        if !commitments.insert(row.receipt) {
            return Err(reject(Invalid::Parent));
        }
        for token in row.resume.into_iter().chain(row.observed) {
            if *owners.entry(token).or_insert(row.stream) != row.stream {
                return Err(reject(Invalid::Owner));
            }
        }
        if row.complete && row.observed.is_none() {
            return Err(reject(Invalid::Resume));
        }
        if let Some(prior) = previous.insert(row.stream, row) {
            if prior.position >= row.position {
                return Err(reject(Invalid::Position));
            }
            if row.position - prior.position == 1 {
                if row.parent != Some(prior.receipt) {
                    return Err(reject(Invalid::Parent));
                }
                if prior.complete && row.resume != prior.observed {
                    return Err(reject(Invalid::Resume));
                }
                gaps.push(false);
                continue;
            }
        }
        // A skipped parent must be absent from the *entire* selection.
        // Reserve its digest so a future record or an unrelated missing
        // predecessor cannot reuse it, even across streams.
        if let Some(parent) = row.parent {
            if row.position == 1 || !commitments.insert(parent) {
                return Err(reject(Invalid::Parent));
            }
        }
        gaps.push(row.resume.is_some());
    }
    Ok(gaps)
}
