//! Check one immutable result per producer across all observed uses.
//! A consumer can see the result while its producer is still running.
use super::Time;
use crate::dependencies::Error;
use serde::{Deserialize, Serialize};

/// Bounds on the producing occurrence, in the common clock.
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Source(pub Option<Time>, pub Option<Time>);

/// Producer index, exact interned commitment, publication time and use time.
/// An adapter assigns equal IDs only to identical signed or recorded inputs.
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Use(pub u32, pub u32, pub Option<Time>, pub Option<Time>);

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Finding {
    Matched,
    Early,
    Gap,
    Conflict,
    Impossible,
}

fn reversed(a: Option<Time>, b: Option<Time>) -> bool {
    matches!((a, b), (Some(x), Some(y)) if x > y)
}

/// Return findings in input order. Check the transitive inequalities even
/// when the intermediate clock is missing. An explicit use permits a tie.
/// The first conflicting or impossible use invalidates the projection.
pub fn check(sources: &[Source], uses: &[Use]) -> Result<Vec<Finding>, Error> {
    let mut seen = vec![None; sources.len()];
    let mut findings = Vec::with_capacity(uses.len());
    for &Use(id, commitment, ready, observed) in uses {
        let i = id as usize;
        let &Source(start, finish) = sources.get(i).ok_or(Error::Unknown(id))?;
        let identity = (commitment, ready);
        let finding = if *seen[i].get_or_insert(identity) != identity {
            Finding::Conflict
        } else if reversed(start, ready) || reversed(ready, finish) || reversed(ready, observed)
            || reversed(start, finish) || reversed(start, observed)
        {
            Finding::Impossible
        } else if start.is_none() || finish.is_none() || ready.is_none() || observed.is_none() {
            Finding::Gap
        } else if observed < finish {
            Finding::Early
        } else {
            Finding::Matched
        };
        findings.push(finding);
    }
    Ok(findings)
}
