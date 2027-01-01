//! Choose how much of a proposed change to keep. Each independently
//! selectable group has a positive value and reaches zero or more output
//! positions. The same position reached through two paths is counted once.
//! The caller supplies eligible groups and the effects of any fixed edits.
use super::closure::Problem;

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    TooLarge,
    Unknown(u32),
    Partition,
    ZeroWeight,
}

pub struct Plan {
    outputs: usize,
    fixed: Vec<u32>,
    groups: Vec<(u32, Vec<u32>)>,
}

/// At price zero all groups are kept. As the price rises above each ratio
/// in order, remove those groups and restore those outputs. An output
/// already lost to a fixed edit can never be restored by this schedule.
#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct Schedule {
    pub reached: Vec<u32>,
    pub steps: Vec<Withdrawal>,
}

#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct Withdrawal {
    pub benefit: u64,
    pub groups: Vec<u32>,
    /// The denominator of the price is the number of restored outputs.
    pub restored: Vec<u32>,
}

impl Plan {
    /// Groups are identified by their position, even when several have
    /// identical effects. Targets and fixed effects may repeat.
    pub fn new(
        outputs: usize, fixed: Vec<u32>, groups: Vec<(u32, Vec<u32>)>,
    ) -> Result<Self, Error> {
        if outputs.checked_add(groups.len()).and_then(|n| u32::try_from(n).ok()).is_none() {
            return Err(Error::TooLarge);
        }
        for &id in fixed.iter().chain(groups.iter().flat_map(|(_, effects)| effects)) {
            if id as usize >= outputs {
                return Err(Error::Unknown(id));
            }
        }
        if groups.iter().any(|(weight, _)| *weight == 0) {
            return Err(Error::ZeroWeight);
        }
        Ok(Self { outputs, fixed, groups })
    }

    /// Keep every group whose effects lie in the target. Fixed edits
    /// remain visible even when they alone exceed the requested scope.
    pub fn within(&self, target: &[u32]) -> Result<Vec<u32>, Error> {
        let mut allowed = vec![false; self.outputs];
        for &id in target {
            *allowed.get_mut(id as usize).ok_or(Error::Unknown(id))? = true;
        }
        Ok(self.groups.iter().enumerate().filter_map(|(i, (_, ids))| {
            ids.iter().all(|&id| allowed[id as usize]).then_some(i as u32)
        }).collect())
    }

    /// For each part of a partition, can one reach exactly those outputs
    /// and no others? Parts are dense and nonempty, in first-seen order.
    pub fn isolated(&self, parts: &[u32]) -> Result<Vec<bool>, Error> {
        if parts.len() != self.outputs {
            return Err(Error::Partition);
        }
        let mut exact = Vec::new();
        for &part in parts {
            if part as usize == exact.len() {
                exact.push(true);
            } else if part as usize > exact.len() {
                return Err(Error::Partition);
            }
        }
        let mut covered = vec![false; self.outputs];
        if let Some(&first) = self.fixed.first() {
            exact.fill(false);
            if self.fixed.iter().all(|&id| parts[id as usize] == parts[first as usize]) {
                exact[parts[first as usize] as usize] = true;
            }
            for &id in &self.fixed {
                covered[id as usize] = true;
            }
        }
        for (_, ids) in &self.groups {
            if let Some(&first) = ids.first() {
                if ids.iter().all(|&id| parts[id as usize] == parts[first as usize]) {
                    for &id in ids {
                        covered[id as usize] = true;
                    }
                }
            }
        }
        for (&part, seen) in parts.iter().zip(covered) {
            exact[part as usize] &= seen;
        }
        Ok(exact)
    }

    /// All maximal optima for benefit minus a linear price per distinct
    /// output reached. Unreachable outputs never enter the optimization.
    pub fn tradeoffs(&self) -> Result<Schedule, Error> {
        let mut weights: Vec<_> = self.groups.iter().map(|&(weight, _)| (weight, 0)).collect();
        let mut positions = vec![u32::MAX; self.outputs];
        let mut ids = Vec::new();
        let mut reached = vec![false; self.outputs];
        for &id in &self.fixed {
            reached[id as usize] = true;
        }
        let mut edges = Vec::new();
        for (i, (_, effects)) in self.groups.iter().enumerate() {
            for &id in effects {
                if reached[id as usize] {
                    continue;
                }
                let pos = &mut positions[id as usize];
                if *pos == u32::MAX {
                    ids.push(id);
                    weights.push((0, 1));
                    *pos = (weights.len() - 1) as u32;
                }
                edges.push((i as u32, *pos));
            }
        }
        for &id in &ids {
            reached[id as usize] = true;
        }
        let reached = reached.iter().enumerate().filter_map(|(i, &yes)| yes.then_some(i as u32)).collect();
        let problem = Problem::new(&weights, &edges).map_err(|_| Error::TooLarge)?;
        let steps = problem.steps().into_iter().map(|step| {
            let mut groups = step.removed;
            let split = groups.partition_point(|&i| (i as usize) < self.groups.len());
            let mut restored: Vec<_> = groups.drain(split..)
                .map(|i| ids[i as usize - self.groups.len()]).collect();
            restored.sort_unstable();
            debug_assert_eq!(restored.len() as u64, step.cost);
            Withdrawal { benefit: step.benefit, groups, restored }
        }).collect();
        Ok(Schedule { reached, steps })
    }
}
