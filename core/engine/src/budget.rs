//! Compile a bounded family of policy forks. A guard names one exact
//! equivalence class of inputs. Every row in it moves together. The index
//! belongs to a checked, immutable baseline and one proposed rule.
pub mod forks;
pub mod sweep;

use serde::Deserialize;
use std::collections::BTreeMap;

/// Which operand won, including ties. A receipt may distinguish the
/// original representation of a limit from an equal computed value.
#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize)]
pub enum Source {
    Explicit,
    Product,
    Floor,
    Ceiling,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Policy {
    pub multiplier: f64,
    pub floor: f64,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Observation {
    pub guard: u32,
    pub estimate: f64,
    pub explicit: Option<f64>,
    pub ceiling: f64,
    pub before: f64,
    /// Only a request already opened by the full comparison may change.
    pub allowed: Option<f64>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    InvalidPolicy,
    InvalidObservation(usize),
    Baseline(usize),
    Unreviewed(usize),
    UnknownGuard(u32),
    RepeatedGuard(u32),
}

impl Policy {
    pub fn limit(&self, row: &Observation) -> f64 {
        self.evaluate(row.estimate, row.explicit, row.ceiling)
    }

    fn evaluate(&self, estimate: f64, explicit: Option<f64>, ceiling: f64) -> f64 {
        self.select(estimate, explicit, ceiling).0
    }

    fn select(self, estimate: f64, explicit: Option<f64>, ceiling: f64) -> (f64, Source) {
        let requested = if let Some(value) = explicit {
            (value, Source::Explicit)
        } else {
            let product = self.multiplier * estimate;
            if product < self.floor { (self.floor, Source::Floor) } else { (product, Source::Product) }
        };
        if requested.0 > ceiling { (ceiling, Source::Ceiling) } else { requested }
    }

    fn valid(&self) -> bool {
        [self.multiplier, self.floor].iter().all(|v| v.is_finite() && *v > 0.0)
    }
}

pub struct Index {
    // A guard can be ineligible as a whole even if one member was reviewed.
    changes: BTreeMap<u32, Result<Vec<usize>, Error>>,
}

impl Index {
    pub fn new(baseline: Policy, proposed: Policy, rows: &[Observation]) -> Result<Self, Error> {
        if !baseline.valid() || !proposed.valid() {
            return Err(Error::InvalidPolicy);
        }
        let mut changes = BTreeMap::new();
        for (i, row) in rows.iter().enumerate() {
            if [row.estimate, row.ceiling, row.before].into_iter()
                .chain(row.explicit).chain(row.allowed)
                .any(|v| !v.is_finite() || v.is_sign_negative())
            {
                return Err(Error::InvalidObservation(i));
            }
            if baseline.limit(row) != row.before {
                return Err(Error::Baseline(i));
            }
            let entry = changes.entry(row.guard).or_insert_with(|| Ok(Vec::new()));
            let after = proposed.limit(row);
            if after != row.before {
                if let Ok(group) = entry {
                    if Some(after) == row.allowed {
                        group.push(i);
                    } else {
                        *entry = Err(Error::Unreviewed(i));
                    }
                }
            }
        }
        Ok(Self { changes })
    }

    /// Only return ordinals. The adapter replays the affected rows with their
    /// original evidence. A mismatch rejects the whole choice before output.
    pub fn select(&self, guards: &[u32]) -> Result<Vec<usize>, Error> {
        let mut result = Vec::new();
        let mut seen = std::collections::BTreeSet::new();
        for &id in guards {
            if !seen.insert(id) {
                return Err(Error::RepeatedGuard(id));
            }
            let changes = self.changes.get(&id).ok_or(Error::UnknownGuard(id))?;
            result.extend_from_slice(changes.as_ref().map_err(|e| *e)?);
        }
        result.sort_unstable();
        Ok(result)
    }
}
