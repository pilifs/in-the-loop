//! Recover the evidence that could justify a decision at a recorded instant.
//! The forest describes possible substitutions, not causal dependencies.
//! A later result must never become evidence for an earlier decision.
pub mod baseline;
pub mod handoffs;
pub mod rollout;

use crate::dependencies::{leaves_first, Error};
use serde::{Deserialize, Serialize};

/// A common exact clock, with the same units and origin for all inputs.
pub type Time = i64;

#[derive(Clone, Copy, Debug, Deserialize)]
pub enum Outcome {
    Excluded,
    Uncertain,
    Completed(Time),
}

/// The first field names the occurrence replaced by this one, if any.
/// An occurrence can have many successors, each with at most one parent.
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Record(pub Option<u32>, pub Outcome);

/// Consumer, decision clock and required roots in declaration order.
#[derive(Clone, Debug, Deserialize)]
pub struct Request(pub u32, pub Option<Time>, pub Vec<u32>);

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Resolution {
    /// Consumers and the union of all requested replacement lines.
    pub relevant: Vec<u32>,
    /// One entry per request, one position per root. None is unresolved.
    pub providers: Vec<Vec<Option<u32>>>,
}

type Candidate = (Option<Time>, u32);

/// Unknown results sort first. To identify a unique witness we need only
/// the first two candidates after excluding the consumer itself. Keep one
/// extra for that exclusion. Every occurrence belongs to exactly one line
/// at each depth, so merging siblings never counts a candidate twice.
#[derive(Clone, Copy, Default)]
struct Earliest([Option<Candidate>; 3]);

impl Earliest {
    fn add(&mut self, mut item: Candidate) {
        for slot in &mut self.0 {
            match slot {
                Some(prior) if item < *prior => std::mem::swap(prior, &mut item),
                Some(_) => (),
                None => {
                    *slot = Some(item);
                    return;
                }
            }
        }
    }

    fn unique(&self, consumer: u32, at: Time) -> Option<u32> {
        let mut eligible = self.0.iter().flatten()
            .filter(|&&(when, id)| id != consumer && when <= Some(at));
        let &(Some(finished), id) = eligible.next()? else { return None };
        (finished < at && eligible.next().is_none()).then_some(id)
    }
}

/// O(records + requirements) time and space even when every request names
/// the head of a long replacement chain. Validate all IDs before returning.
pub fn resolve(records: &[Record], requests: &[Request]) -> Result<Resolution, Error> {
    resolve_inputs(records, requests.iter().map(|r| (r.0, r.1, r.2.as_slice())))
}

fn resolve_inputs<'a>(
    records: &[Record],
    requests: impl ExactSizeIterator<Item = (u32, Option<Time>, &'a [u32])> + Clone,
) -> Result<Resolution, Error> {
    let order = leaves_first(records.len(), |i| records[i].0)?;
    let mut relevant = vec![false; records.len()];
    for (id, _, roots) in requests.clone() {
        if id as usize >= records.len() { return Err(Error::Unknown(id)); }
        for &id in roots {
            *relevant.get_mut(id as usize).ok_or(Error::Unknown(id))? = true;
        }
    }
    // Only the descendants of requested roots can be witnesses. A
    // consumer's own successors are irrelevant unless it too is required.
    for &id in order.iter().rev() {
        if let Some(parent) = records[id as usize].0 {
            relevant[id as usize] |= relevant[parent as usize];
        }
    }
    let mut index = vec![Earliest::default(); records.len()];
    for id in order {
        let i = id as usize;
        if !relevant[i] { continue; }
        let Record(parent, outcome) = records[i];
        match outcome {
            Outcome::Excluded => (),
            Outcome::Uncertain => index[i].add((None, id)),
            Outcome::Completed(time) => index[i].add((Some(time), id)),
        }
        if let Some(p) = parent {
            let earliest = index[i];
            for item in earliest.0.into_iter().flatten() {
                index[p as usize].add(item);
            }
        }
    }
    let mut providers = Vec::with_capacity(requests.len());
    for (id, at, roots) in requests {
        relevant[id as usize] = true;
        providers.push(roots.iter().map(|&key| {
            at.and_then(|time| index[key as usize].unique(id, time))
        }).collect());
    }
    let relevant = relevant.iter().enumerate()
        .filter_map(|(i, used)| used.then_some(i as u32)).collect();
    Ok(Resolution { relevant, providers })
}

/// One witnessed provider. The ordinal names a decision in this same
/// ordered stream if the provider also depended on earlier evidence.
/// The external change and gap flags describe its own result independently.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub struct Source(pub Option<u32>, pub bool, pub bool);

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
pub enum Visibility {
    Earlier,
    Later,
    Unknown,
}

/// A selected occurrence requires visibility of every provider. A known
/// late observation suffices to establish a change despite a clock tie on
/// another source. A gap in the original decision takes precedence.
#[derive(Debug, Deserialize, Serialize, PartialEq, Eq)]
pub struct Step {
    pub supported: bool,
    pub selected: bool,
    pub visibility: Visibility,
    pub sources: Vec<Source>,
}

/// Only these three facts survive from earlier decisions at a snapshot.
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
enum Support {
    Available,
    Blocked,
    Unknown,
}

#[derive(Clone, Debug, Default, Deserialize, Serialize, PartialEq, Eq)]
pub struct State(Vec<Support>);

#[derive(Clone, Copy, Debug, Default)]
struct Mark {
    changed: u64,
    unknown: u64,
}

/// Each bit is one alternative. A source might depend on an earlier
/// occurrence or have an unsupported result of its own. Preserve both its
/// position and the first reason for uncertainty in declaration order.
#[derive(Default)]
struct Masks {
    direct: u64,
    dependent: u64,
    missing: u64,
    prior: u64,
    external: u64,
    visibility: u64,
    blocked: Vec<usize>,
}

impl Masks {
    fn mark(&self) -> Mark {
        Mark {
            changed: self.direct | self.dependent,
            unknown: self.missing | self.prior | self.external | self.visibility,
        }
    }
}

/// One position per decision, including gaps. Supplying a forward reference
/// leaves its support unresolved. A prior result is never backfilled later.
fn evaluate(
    prior: impl Fn(usize) -> Option<Mark>, step: &Step, lanes: u64, active: u64, detail: bool,
) -> Masks {
    let mut decision = Masks::default();
    let mut blocked = 0;
    for (i, &Source(index, changed, unknown)) in step.sources.iter().enumerate() {
        let mut causes = if changed { lanes } else { 0 };
        if let Some(index) = index {
            let parent = prior(index as usize)
                .unwrap_or(Mark { changed: 0, unknown: lanes });
            causes |= parent.changed;
            decision.prior |= parent.unknown & !decision.external;
        }
        if unknown {
            decision.external |= lanes & !decision.prior;
        }
        if causes != 0 {
            blocked |= causes;
            if detail {
                decision.blocked.push(i);
            }
        }
    }
    if !step.supported {
        decision.missing = lanes;
        decision.prior = 0;
        decision.external = 0;
        return decision;
    }
    decision.dependent = blocked;
    decision.prior &= !blocked;
    decision.external &= !blocked;
    if step.selected {
        let applicable = active & !(blocked | decision.prior | decision.external);
        match step.visibility {
            Visibility::Earlier => (),
            Visibility::Later => decision.direct = applicable,
            Visibility::Unknown => decision.visibility = applicable,
        }
    }
    decision
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Finding {
    Same,
    Changed,
    Dependent,
    MissingBaseline,
    MissingDecision,
    MissingResult,
    MissingVisibility,
}

/// Finding and all independently known blockers, by input position.
#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Decision(pub Finding, pub Vec<usize>);

/// The ordinary event rule has a single lane and retains every blocker.
#[derive(Clone, Copy, Debug, Serialize)]
pub struct Gate;

impl crate::Rule for Gate {
    type State = State;
    type Input = Step;
    type Decision = Decision;
    type Effect = ();

    fn transition(
        &self, state: &mut State, _: crate::At, step: &Step, _: &mut Vec<()>,
    ) -> Decision {
        let prior = |i: usize| state.0.get(i).map(|support| Mark {
            changed: u64::from(*support == Support::Blocked),
            unknown: u64::from(*support == Support::Unknown),
        });
        let d = evaluate(prior, step, 1, 1, true);
        let (finding, support) = if d.missing != 0 {
            (Finding::MissingBaseline, Support::Unknown)
        } else if d.prior != 0 {
            (Finding::MissingDecision, Support::Unknown)
        } else if d.external != 0 {
            (Finding::MissingResult, Support::Unknown)
        } else if d.visibility != 0 {
            (Finding::MissingVisibility, Support::Unknown)
        } else if d.direct != 0 {
            (Finding::Changed, Support::Blocked)
        } else if d.dependent != 0 {
            (Finding::Dependent, Support::Blocked)
        } else {
            (Finding::Same, Support::Available)
        };
        state.0.push(support);
        Decision(finding, d.blocked)
    }
}

/// Evaluate up to 64 alternatives at once. For each step the activation
/// callback returns a bit per alternative. The visitor receives the step
/// index and three disjoint masks for direct, dependent and unknown.
/// Remaining bits within the selected width are preserved.
pub fn sweep(
    steps: &[Step],
    width: u32,
    mut active: impl FnMut(usize) -> u64,
    mut visit: impl FnMut(usize, u64, u64, u64),
) -> Result<(), Error> {
    variations(steps, width, |i| (active(i), 0), |i, d, b, u, _| visit(i, d, b, u))
}

// Each alternative may independently activate a proposal and lose
// baseline support. A gap overrides even an otherwise certain blocker.
// Feed the resulting mark to the next decision, never the unmasked one.
fn variations(
    steps: &[Step],
    width: u32,
    mut masks: impl FnMut(usize) -> (u64, u64),
    mut visit: impl FnMut(usize, u64, u64, u64, u64),
) -> Result<(), Error> {
    if !(1..=64).contains(&width) || steps.len() > u32::MAX as usize {
        return Err(Error::TooLarge);
    }
    let lanes = u64::MAX >> (64 - width);
    let mut prior = Vec::with_capacity(steps.len());
    for (i, step) in steps.iter().enumerate() {
        let (active, losses) = masks(i);
        let missing = if step.supported { lanes & losses } else { 0 };
        let d = evaluate(|j| prior.get(j).copied(), step, lanes, active & lanes, false);
        let mark = d.mark();
        let unknown = mark.unknown | missing;
        visit(i, d.direct & !missing, d.dependent & !missing, unknown, missing);
        prior.push(Mark { changed: mark.changed & !missing, unknown });
    }
    Ok(())
}
