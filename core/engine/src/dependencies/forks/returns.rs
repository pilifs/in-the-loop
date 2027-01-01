//! Check competing experiments against the same incoming forecast.
//! An experiment may use an earlier transfer. Other members of the
//! current batch cannot qualify its inputs.
use super::{Edit, Forks, Impact, Invalid, BASE, CHANGE, EDIT, GAP};
use crate::dependencies::Error;
use serde::Serialize;
use std::collections::BTreeMap;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum ReturnStatus {
    Unaffected,
    #[serde(rename = "incomplete reference")]
    IncompleteReference,
    #[serde(rename = "incomplete source")]
    IncompleteSource,
    #[serde(rename = "changed source")]
    ChangedSource,
    Matched,
    Different,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Returns {
    /// One per submitted pair, even when another supplier won.
    pub statuses: Vec<ReturnStatus>,
    /// The resulting comparison includes only necessary substitutions.
    pub after: Impact,
}

impl Forks {
    /// Check (reference file, observed file) pairs. The caller binds the
    /// observed files to their attempts and checks the declared procedure.
    /// Prefer the first usable match per reference, otherwise the first
    /// usable difference. Neither can displace an earlier verified match.
    pub fn returns(&mut self, forecast: &Edit, returns: &[(u32, u32)]) -> Result<Returns, Invalid> {
        use ReturnStatus::*;
        let before = self.analyze(forecast)?;
        let mut statuses = Vec::with_capacity(returns.len());
        let mut chosen = BTreeMap::new();
        for &(old, new) in returns {
            for id in [old, new] {
                if id as usize >= self.children.len() { return Err(Invalid::Graph(Error::Unknown(id))); }
                if self.artifact(id).is_none() { return Err(Invalid::NotBytes(id)); }
            }
            let target = self.marks[old as usize];
            let source = self.marks[new as usize];
            if target & EDIT != 0 { return Err(Invalid::Unsupported(old)); }
            let status = if target & (GAP | BASE) != 0 { IncompleteReference }
                else if target & CHANGE == 0 { Unaffected }
                else if source & (GAP | BASE) != 0 { IncompleteSource }
                else if source & CHANGE != 0 { ChangedSource }
                else if self.artifact(old) == self.artifact(new) { Matched }
                else { Different };
            if matches!(status, Matched | Different) {
                let pair = chosen.entry(old).or_insert((new, status));
                if status == Matched && pair.1 == Different { *pair = (new, status); }
            }
            statuses.push(status);
        }
        if chosen.is_empty() { return Ok(Returns { statuses, after: before }); }
        let mut pairs: BTreeMap<_, _> = forecast.replacements.iter().copied().collect();
        pairs.extend(chosen.into_iter().map(|(a, (b, _))| (a, b)));
        // Revisit old substitutions too. A new upstream match can make an
        // earlier one redundant or be needed to ground an earlier source.
        let after = self.offers(&Edit {
            changed: forecast.changed.clone(), withheld: forecast.withheld.clone(),
            replacements: pairs.into_iter().collect(),
        })?;
        Ok(Returns { statuses, after })
    }
}
