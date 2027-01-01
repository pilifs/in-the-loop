//! Replay restrictions of one budget edit on independent observations.
//! The host owns policy names, evidence, gap reporting and wire encoding.
//! Here a group and a position are opaque ordinals, all limits share a unit,
//! and a crossing is a recorded measurement, never a predicted outcome.
use super::{Observation, Policy};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

#[derive(Clone, Debug, Deserialize)]
pub struct Stage {
    pub explicit: Option<f64>,
    pub before: f64,
    pub after: f64,
    pub elapsed: Option<f64>,
}

/// One supported occurrence to which the parent actually applied the edit.
/// Include even those with equal effective limits. Their wire types may differ.
#[derive(Clone, Debug, Deserialize)]
pub struct Trial {
    pub budget: Observation,
    pub intended: bool,
    pub passed: bool,
    pub stages: Vec<Stage>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Invalid {
    Policy,
    Budget(usize),
    Stage(usize, usize),
    Position(u32),
}

struct Effect {
    group: u32,
    intended: bool,
    passed: bool,
    changed: bool,
    changed_stages: usize,
    crossed: bool,
}

/// One immutable compilation. The number of stored effects is independent
/// of the number of stages or subsequent forks.
pub struct Forks(Vec<Effect>);

#[derive(Debug, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Delta {
    /// All rows whose decision function changed, including numeric ties.
    pub substitute: Vec<u32>,
    /// Requests the parent changed that again have their original inputs.
    pub restored: Vec<u32>,
    pub covered: Vec<u32>,
    pub covered_passes: usize,
    /// Remaining changed requests, in observation order.
    pub pending: Vec<u32>,
    pub unexpected: usize,
    pub first_unexpected: Option<u32>,
    pub changed_stages: usize,
    pub crossings: usize,
    pub crossing_passes: usize,
    pub first_crossing: Option<u32>,
}

fn valid(n: f64) -> bool {
    n.is_finite() && !n.is_sign_negative()
}

impl Forks {
    /// Check the entire projection against both policies before allowing
    /// a restriction. Refuse negative zero since it can change a commitment.
    pub fn new(base: Policy, edit: Policy, rows: &[Trial]) -> Result<Self, Invalid> {
        if !base.valid() || !edit.valid() || rows.len() > u32::MAX as usize {
            return Err(Invalid::Policy);
        }
        let mut effects = Vec::with_capacity(rows.len());
        for (i, trial) in rows.iter().enumerate() {
            let row = &trial.budget;
            let after = edit.limit(row);
            if ![row.estimate, row.ceiling, row.before].into_iter()
                .chain(row.explicit).chain(row.allowed).all(valid)
                || base.limit(row) != row.before || row.allowed != Some(after)
            {
                return Err(Invalid::Budget(i));
            }
            let mut effect = Effect {
                group: row.guard,
                intended: trial.intended,
                passed: trial.passed,
                changed: row.before != after,
                changed_stages: 0,
                crossed: false,
            };
            for (j, stage) in trial.stages.iter().enumerate() {
                let limit = |budget: f64| stage.explicit.map_or(budget, |n| n.min(budget));
                if ![stage.before, stage.after].into_iter()
                    .chain(stage.explicit).chain(stage.elapsed).all(valid)
                    || limit(row.before) != stage.before || limit(after) != stage.after
                {
                    return Err(Invalid::Stage(i, j));
                }
                effect.changed_stages += usize::from(stage.before != stage.after);
                effect.crossed |= stage.elapsed.is_some_and(|n| stage.after < n && n <= stage.before);
            }
            effects.push(effect);
        }
        Ok(Self(effects))
    }

    /// Restore a union of whole groups and individual observations. Empty
    /// groups are permitted. Duplicate explanations cannot count twice.
    pub fn restrict(&self, groups: &[u32], positions: &[u32]) -> Result<Delta, Invalid> {
        let mut restore = vec![false; self.0.len()];
        for &i in positions {
            *restore.get_mut(i as usize).ok_or(Invalid::Position(i))? = true;
        }
        let groups = groups.iter().copied().collect::<BTreeSet<_>>();
        let mut delta = Delta::default();
        for (i, (effect, keep)) in self.0.iter().zip(restore).enumerate() {
            let position = i as u32;
            if keep || groups.contains(&effect.group) {
                delta.substitute.push(position);
                if effect.changed {
                    delta.restored.push(position);
                }
                if effect.crossed {
                    delta.covered.push(position);
                    delta.covered_passes += usize::from(effect.passed);
                }
            } else if effect.changed {
                delta.pending.push(position);
                if !effect.intended {
                    delta.unexpected += 1;
                    delta.first_unexpected.get_or_insert(position);
                }
                delta.changed_stages += effect.changed_stages;
                if effect.crossed {
                    delta.crossings += 1;
                    delta.crossing_passes += usize::from(effect.passed);
                    delta.first_crossing.get_or_insert(position);
                }
            }
        }
        Ok(delta)
    }
}
