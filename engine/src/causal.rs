//! Replay decisions sharing mutable contexts. Positions are positive journal
//! coordinates. Gaps may contain records outside this projection.
use crate::{At, Rule};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

mod attributed;
pub use attributed::{Attributed, Origin};
mod alternatives;
pub use alternatives::{Alternatives, Choice, ChoiceError};
mod ranges;
pub use ranges::{regions, survey, Outcome, Region, Summary};

/// Original divergence and last propagation along this context. At a join
/// prefer the earliest cause, breaking ties by the earlier incoming edge.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub struct Cause(pub u64, pub u64);

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Test {
    Same,
    Changed,
    /// Value and original result of an inclusive comparison.
    AtLeast(u64, bool),
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Step {
    pub position: u64,
    /// Observed only. A fork reads its parent without updating it.
    pub reads: Vec<u32>,
    /// Every update also depends on the previous contents of that key.
    pub writes: Vec<u32>,
    pub test: Test,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Decision {
    Same,
    Changed,
    Dependent(Cause),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Invalid {
    State,
    Order,
    Overflow,
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize)]
pub struct State {
    through: u64,
    blocked: BTreeMap<u32, Cause>,
}

impl<'de> Deserialize<'de> for State {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct Saved {
            through: u64,
            #[serde(deserialize_with = "entries")]
            blocked: Vec<(u32, Cause)>,
        }
        // Retain duplicate keys until restore checks them. Deserializing
        // straight into a map would silently discard the first occurrence.
        fn entries<'de, D: serde::Deserializer<'de>>(input: D) -> Result<Vec<(u32, Cause)>, D::Error> {
            struct Entries;
            impl<'de> serde::de::Visitor<'de> for Entries {
                type Value = Vec<(u32, Cause)>;
                fn expecting(&self, fmt: &mut std::fmt::Formatter) -> std::fmt::Result {
                    fmt.write_str("a map of context identifiers to causes")
                }
                fn visit_map<M: serde::de::MapAccess<'de>>(self, mut map: M) -> Result<Self::Value, M::Error> {
                    let mut entries = Vec::new();
                    while let Some(entry) = map.next_entry()? {
                        entries.push(entry);
                    }
                    Ok(entries)
                }
            }
            input.deserialize_map(Entries)
        }
        let saved = Saved::deserialize(deserializer)?;
        Self::restore(saved.through, saved.blocked)
            .map_err(|_| serde::de::Error::custom("invalid causal state"))
    }
}

// The decision runs before any writes. Rules using the original turn format
// need only an offset per key, while a review can retain the path to it.
pub(crate) fn propagate<T: Copy + Ord, D>(
    blocked: &mut BTreeMap<u32, T>,
    reads: impl Iterator<Item = u32>,
    writes: impl Iterator<Item = u32> + Clone,
    decide: impl FnOnce(Option<T>) -> (D, Option<T>),
) -> D {
    join(blocked, reads, writes, T::min, decide)
}

// Scalar replay joins by earliest cause. Symbolic replay intersects the
// sets of bounds still supported by every context. Both read before writing.
fn join<T: Copy, D>(
    blocked: &mut BTreeMap<u32, T>,
    reads: impl Iterator<Item = u32>,
    writes: impl Iterator<Item = u32> + Clone,
    combine: impl FnMut(T, T) -> T,
    decide: impl FnOnce(Option<T>) -> (D, Option<T>),
) -> D {
    let prior = reads.chain(writes.clone()).filter_map(|key| blocked.get(&key).copied()).reduce(combine);
    let (decision, next) = decide(prior);
    if let Some(cause) = next {
        for key in writes {
            blocked.insert(key, cause);
        }
    }
    decision
}

impl State {
    /// The caller verifies the external prefix, key mapping and policy pin.
    pub fn restore(through: u64, saved: impl IntoIterator<Item = (u32, Cause)>) -> Result<Self, Invalid> {
        let mut blocked = BTreeMap::new();
        for (key, cause @ Cause(first, via)) in saved {
            if first == 0 || first > via || via > through || blocked.insert(key, cause).is_some() {
                return Err(Invalid::State);
            }
        }
        Ok(Self { through, blocked })
    }

    pub fn blocked(&self) -> &BTreeMap<u32, Cause> {
        &self.blocked
    }
}

/// A candidate tests admissible inputs against an inclusive lower bound.
/// None replays the original branch. Changed represents an unconditional
/// divergence on an edited branch, including an unsupported decision.
#[derive(Clone, Copy, Debug, Serialize)]
pub struct Review {
    pub bound: Option<u64>,
}

impl Review {
    /// Validate the entire range first. A bad suffix leaves a warm prefix intact.
    pub fn replay(&self, state: &mut State, through: u64, steps: &[Step]) -> Result<Vec<Decision>, Invalid> {
        let mut last = state.through;
        for step in steps {
            if step.position <= last {
                return Err(Invalid::Order);
            }
            last = step.position;
        }
        if last > through {
            return Err(Invalid::Order);
        }
        let decisions = steps.iter().map(|step| self.apply(state, step)).collect();
        state.through = through;
        Ok(decisions)
    }

    fn apply(&self, state: &mut State, step: &Step) -> Decision {
        let pos = step.position;
        state.through = pos;
        propagate(
            &mut state.blocked,
            step.reads.iter().copied(),
            step.writes.iter().copied(),
            |prior| {
                if let Some(cause) = prior {
                    return (Decision::Dependent(cause), Some(Cause(cause.0, pos)));
                }
                let changed = self.bound.is_some_and(|bound| !step.test.agrees(bound));
                if changed {
                    (Decision::Changed, Some(Cause(pos, pos)))
                } else {
                    (Decision::Same, None)
                }
            },
        )
    }
}

impl Rule for Review {
    type Input = Step;
    type State = State;
    type Decision = Result<Decision, Invalid>;
    type Effect = ();

    fn transition(
        &self,
        state: &mut State,
        _: At,
        step: &Step,
        _: &mut Vec<()>,
    ) -> Self::Decision {
        if step.position <= state.through {
            return Err(Invalid::Order);
        }
        Ok(self.apply(state, step))
    }
}
